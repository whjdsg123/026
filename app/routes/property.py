from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.models import User, Owner, Property, PropertyProcess
from app.services import PropertyService, NotificationService

property_bp = Blueprint('property', __name__)


@property_bp.route('', methods=['GET'])
@jwt_required()
def get_properties():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    filters = {}
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            filters['owner_id'] = owner.id
    
    for key in ['building', 'unit', 'status']:
        value = request.args.get(key)
        if value:
            filters[key] = value
    
    pagination = PropertyService.get_properties(filters, page, per_page)
    
    return jsonify({
        'properties': [p.to_dict() for p in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@property_bp.route('/<int:property_id>', methods=['GET'])
@jwt_required()
def get_property(property_id):
    property_obj = PropertyService.get_property_by_id(property_id)
    
    if not property_obj:
        return jsonify({'message': '房产不存在'}), 404
    
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner and property_obj.owner_id != owner.id:
            return jsonify({'message': '无权访问该房产'}), 403
    
    result = property_obj.to_dict()
    result['processes'] = [p.to_dict() for p in property_obj.processes]
    
    return jsonify(result)


@property_bp.route('', methods=['POST'])
@jwt_required()
def create_property():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    
    property_obj, error = PropertyService.create_property(data)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '房产创建成功',
        'property': property_obj.to_dict()
    }), 201


@property_bp.route('/<int:property_id>', methods=['PUT'])
@jwt_required()
def update_property(property_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    
    property_obj, error = PropertyService.update_property(property_id, data)
    
    if error:
        return jsonify({'message': error}), 404
    
    return jsonify({
        'message': '房产更新成功',
        'property': property_obj.to_dict()
    })


@property_bp.route('/<int:property_id>/process', methods=['POST'])
@jwt_required()
def start_process(property_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'owner']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    process_type = data.get('process_type')
    
    if process_type not in ['交付', '装修', '退租']:
        return jsonify({'message': '无效的流程类型'}), 400
    
    process, error = PropertyService.start_process(property_id, process_type, data)
    
    if error:
        return jsonify({'message': error}), 400
    
    NotificationService.send_to_staff(
        notification_type='流程提醒',
        title=f'新{process_type}流程待处理',
        content=f'房产{process.property.property_number}发起了{process_type}流程，请及时处理。',
        related_type='process',
        related_id=process.id
    )
    
    return jsonify({
        'message': f'{process_type}流程已启动',
        'process': process.to_dict()
    }), 201


@property_bp.route('/process/<int:process_id>/approve', methods=['POST'])
@jwt_required()
def approve_process(process_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    approve = data.get('approve', True)
    remark = data.get('remark')
    
    process, error = PropertyService.approve_process(process_id, user_id, remark, approve)
    
    if error:
        return jsonify({'message': error}), 400
    
    if process.property and process.property.owner:
        owner = process.property.owner
        NotificationService.create_notification(
            user_id=owner.user_id,
            notification_type='流程通知',
            title=f'您的{process.process_type}流程已{"通过" if approve else "被拒绝"}',
            content=f'您的{process.process_type}流程已{"通过审核，正在处理中" if approve else f"被拒绝，原因：{remark or '未说明'}"}。',
            related_type='process',
            related_id=process.id
        )
    
    return jsonify({
        'message': '审核完成',
        'process': process.to_dict()
    })


@property_bp.route('/process/<int:process_id>/complete', methods=['POST'])
@jwt_required()
def complete_process(process_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    
    process, error = PropertyService.complete_process(process_id, data)
    
    if error:
        return jsonify({'message': error}), 400
    
    if process.property and process.property.owner:
        owner = process.property.owner
        NotificationService.create_notification(
            user_id=owner.user_id,
            notification_type='流程通知',
            title=f'{process.process_type}流程已完成',
            content=f'您的{process.process_type}流程已完成。',
            related_type='process',
            related_id=process.id
        )
    
    return jsonify({
        'message': '流程已完成',
        'process': process.to_dict()
    })


@property_bp.route('/<int:property_id>/assign-owner', methods=['POST'])
@jwt_required()
def assign_owner(property_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    owner_id = data.get('owner_id')
    
    property_obj, error = PropertyService.assign_owner(property_id, owner_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '业主分配成功',
        'property': property_obj.to_dict()
    })


@property_bp.route('/processes', methods=['GET'])
@jwt_required()
def get_processes():
    property_id = request.args.get('property_id', type=int)
    process_type = request.args.get('process_type')
    
    if not property_id:
        return jsonify({'message': '请提供房产ID'}), 400
    
    processes = PropertyService.get_processes(property_id, process_type)
    
    return jsonify({
        'processes': [p.to_dict() for p in processes]
    })
