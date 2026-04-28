from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime

from app.extensions import db
from app.models import User, Owner, Property, PropertyFee, FeeFreeze
from app.services import FeeService, NotificationService, TodoService

fee_bp = Blueprint('fee', __name__)


@fee_bp.route('/records', methods=['GET'])
@jwt_required()
def get_fee_records():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    owner_id = None
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            owner_id = owner.id
    
    property_id = request.args.get('property_id', type=int)
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    status = request.args.get('status')
    
    pagination = FeeService.get_fee_records(
        owner_id=owner_id,
        property_id=property_id,
        year=year,
        month=month,
        status=status,
        page=page,
        per_page=per_page
    )
    
    return jsonify({
        'fees': [f.to_dict() for f in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@fee_bp.route('/outstanding', methods=['GET'])
@jwt_required()
def get_outstanding_fees():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role != 'owner':
        return jsonify({'message': '仅业主可查询欠费信息'}), 403
    
    owner = Owner.query.filter_by(user_id=user_id).first()
    if not owner:
        return jsonify({'message': '业主信息不存在'}), 404
    
    fees, total_outstanding = FeeService.get_owner_outstanding_fees(owner.id)
    
    return jsonify({
        'outstanding_fees': [f.to_dict() for f in fees],
        'total_outstanding': total_outstanding
    })


@fee_bp.route('/pay', methods=['POST'])
@jwt_required()
def pay_fee():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    data = request.get_json()
    fee_id = data.get('fee_id')
    amount = data.get('amount')
    payment_method = data.get('payment_method', '在线支付')
    transaction_id = data.get('transaction_id')
    
    fee_record = PropertyFee.query.get(fee_id)
    if not fee_record:
        return jsonify({'message': '缴费记录不存在'}), 404
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if not owner or owner.id != fee_record.owner_id:
            return jsonify({'message': '无权操作该缴费记录'}), 403
    
    fee_record, error = FeeService.pay_fee(fee_id, amount, payment_method, transaction_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '缴费成功',
        'fee': fee_record.to_dict()
    })


@fee_bp.route('/freeze', methods=['POST'])
@jwt_required()
def freeze_fee():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    year = data.get('year', datetime.now().year)
    month = data.get('month', datetime.now().month)
    
    if data.get('batch'):
        results = FeeService.batch_freeze_monthly_fees(year, month)
        return jsonify({
            'message': f'批量冻结{year}年{month}月物业费完成',
            'results': results
        })
    
    owner_id = data.get('owner_id')
    property_id = data.get('property_id')
    
    if not owner_id or not property_id:
        return jsonify({'message': '请提供业主ID和房产ID'}), 400
    
    freeze, error = FeeService.freeze_monthly_fee(owner_id, property_id, year, month)
    
    if error and not freeze:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '冻结成功',
        'freeze': freeze.to_dict() if freeze else None,
        'warning': error
    })


@fee_bp.route('/check-access', methods=['GET'])
@jwt_required()
def check_access():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role != 'owner':
        return jsonify({'access_allowed': True, 'message': '非业主用户无门禁限制'})
    
    owner = Owner.query.filter_by(user_id=user_id).first()
    if not owner:
        return jsonify({'message': '业主信息不存在'}), 404
    
    access_allowed, message = FeeService.check_access_allowed(owner.id)
    
    return jsonify({
        'access_allowed': access_allowed,
        'message': message
    })


@fee_bp.route('/freezes', methods=['GET'])
@jwt_required()
def get_freezes():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    query = FeeFreeze.query
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            query = query.filter_by(owner_id=owner.id)
    
    property_id = request.args.get('property_id', type=int)
    if property_id:
        query = query.filter_by(property_id=property_id)
    
    is_active = request.args.get('is_active')
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    freezes = query.order_by(FeeFreeze.freeze_date.desc()).all()
    
    return jsonify({
        'freezes': [f.to_dict() for f in freezes]
    })


@fee_bp.route('/send-reminders', methods=['POST'])
@jwt_required()
def send_reminders():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    days_before = data.get('days_before', 7)
    
    count = FeeService.send_due_reminders(days_before)
    
    return jsonify({
        'message': f'已发送{count}条催缴通知'
    })


@fee_bp.route('/calculate', methods=['GET'])
@jwt_required()
def calculate_fee():
    area = request.args.get('area', type=float)
    
    if not area:
        property_id = request.args.get('property_id', type=int)
        if property_id:
            property_obj = Property.query.get(property_id)
            if property_obj:
                area = property_obj.area
    
    if not area:
        return jsonify({'message': '请提供面积或房产ID'}), 400
    
    monthly_fee = FeeService.calculate_monthly_fee(area)
    
    return jsonify({
        'area': area,
        'monthly_fee': monthly_fee,
        'quarterly_fee': monthly_fee * 3,
        'yearly_fee': monthly_fee * 12
    })
