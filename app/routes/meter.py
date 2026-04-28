from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.models import User, Owner, Property
from app.services import MeterReadingService, NotificationService, TodoService

meter_bp = Blueprint('meter', __name__)


@meter_bp.route('', methods=['POST'])
@jwt_required()
def create_reading():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    data['read_by'] = user_id
    
    reading, error = MeterReadingService.create_reading(data)
    
    if error:
        return jsonify({'message': error}), 400
    
    property_obj = Property.query.get(data.get('property_id'))
    if property_obj and property_obj.owner:
        owner = property_obj.owner
        
        meter_type_name = {
            'water': '水费',
            'electricity': '电费',
            'gas': '燃气费'
        }.get(data.get('meter_type'), data.get('meter_type'))
        
        NotificationService.create_notification(
            user_id=owner.user_id,
            notification_type='抄表通知',
            title=f'{meter_type_name}抄表通知',
            content=f'您的房产{property_obj.property_number}本期{meter_type_name}读数：{data.get("reading_value")}，'
                    f'使用量：{reading.consumption if reading.consumption else "待核算"}。',
            related_type='meter_reading',
            related_id=reading.id
        )
    
    return jsonify({
        'message': '抄表记录创建成功',
        'reading': reading.to_dict()
    }), 201


@meter_bp.route('', methods=['GET'])
@jwt_required()
def get_readings():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    filters = {}
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            properties = owner.properties.all()
            property_ids = [p.id for p in properties]
            if not property_ids:
                return jsonify({
                    'readings': [],
                    'total': 0,
                    'pages': 0,
                    'current_page': page
                })
            filters['property_id'] = property_ids
    else:
        property_id = request.args.get('property_id', type=int)
        if property_id:
            filters['property_id'] = property_id
    
    meter_type = request.args.get('meter_type')
    read_by = request.args.get('read_by', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    is_billed = request.args.get('is_billed')
    
    if is_billed is not None:
        is_billed = is_billed.lower() == 'true'
    
    pagination = MeterReadingService.get_readings(
        property_id=filters.get('property_id'),
        meter_type=meter_type,
        read_by=read_by,
        start_date=start_date,
        end_date=end_date,
        is_billed=is_billed,
        page=page,
        per_page=per_page
    )
    
    return jsonify({
        'readings': [r.to_dict() for r in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@meter_bp.route('/<int:reading_id>', methods=['GET'])
@jwt_required()
def get_reading(reading_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    reading = MeterReadingService.get_reading_by_id(reading_id)
    if not reading:
        return jsonify({'message': '抄表记录不存在'}), 404
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            property_obj = Property.query.get(reading.property_id)
            if not property_obj or property_obj.owner_id != owner.id:
                return jsonify({'message': '无权访问该抄表记录'}), 403
    
    return jsonify(reading.to_dict())


@meter_bp.route('/<int:reading_id>', methods=['PUT'])
@jwt_required()
def update_reading(reading_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    
    reading, error = MeterReadingService.update_reading(reading_id, data)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '抄表记录更新成功',
        'reading': reading.to_dict()
    })


@meter_bp.route('/<int:reading_id>', methods=['DELETE'])
@jwt_required()
def delete_reading(reading_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    reading, error = MeterReadingService.delete_reading(reading_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({'message': '抄表记录已删除'})


@meter_bp.route('/property/<int:property_id>/latest', methods=['GET'])
@jwt_required()
def get_latest_readings(property_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            property_obj = Property.query.get(property_id)
            if not property_obj or property_obj.owner_id != owner.id:
                return jsonify({'message': '无权访问该房产'}), 403
    
    meter_type = request.args.get('meter_type')
    
    latest = MeterReadingService.get_property_latest_reading(property_id, meter_type)
    
    return jsonify(latest)


@meter_bp.route('/property/<int:property_id>/statistics', methods=['GET'])
@jwt_required()
def get_monthly_statistics(property_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    
    if not year or not month:
        return jsonify({'message': '请提供年份和月份'}), 400
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            property_obj = Property.query.get(property_id)
            if not property_obj or property_obj.owner_id != owner.id:
                return jsonify({'message': '无权访问该房产'}), 403
    
    stats = MeterReadingService.get_monthly_statistics(property_id, year, month)
    
    return jsonify(stats)


@meter_bp.route('/mark-billed', methods=['POST'])
@jwt_required()
def mark_as_billed():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    reading_ids = data.get('reading_ids', [])
    
    if not reading_ids:
        return jsonify({'message': '请提供抄表记录ID列表'}), 400
    
    count = MeterReadingService.mark_as_billed(reading_ids)
    
    return jsonify({
        'message': f'已标记{count}条抄表记录为已结算'
    })
