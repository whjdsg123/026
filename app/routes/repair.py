from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime

from app.extensions import db
from app.models import User, Owner, Property, RepairRequest
from app.services import RepairService, NotificationService, TodoService

repair_bp = Blueprint('repair', __name__)


@repair_bp.route('', methods=['GET'])
@jwt_required()
def get_repairs():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    owner_id = None
    assigned_to = None
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user_id).first()
        if owner:
            owner_id = user_id
    elif user.role in ['staff', 'maintenance']:
        assigned_to = user_id
    
    status = request.args.get('status')
    priority = request.args.get('priority')
    
    pagination = RepairService.get_requests(
        owner_id=owner_id,
        status=status,
        priority=priority,
        assigned_to=assigned_to,
        page=page,
        per_page=per_page
    )
    
    return jsonify({
        'repairs': [r.to_dict() for r in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@repair_bp.route('/<int:repair_id>', methods=['GET'])
@jwt_required()
def get_repair(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    repair = RepairService.get_request_by_id(repair_id)
    if not repair:
        return jsonify({'message': '报修记录不存在'}), 404
    
    if user.role == 'owner' and repair.owner_id != user_id:
        return jsonify({'message': '无权访问该报修记录'}), 403
    
    result = repair.to_dict()
    result['images'] = [img.to_dict() for img in repair.images]
    
    return jsonify(result)


@repair_bp.route('', methods=['POST'])
@jwt_required()
def create_repair():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    data = request.get_json()
    
    repair, error = RepairService.create_request(user_id, data)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '报修申请已提交',
        'repair': repair.to_dict()
    }), 201


@repair_bp.route('/<int:repair_id>/accept', methods=['POST'])
@jwt_required()
def accept_repair(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff']:
        return jsonify({'message': '权限不足'}), 403
    
    repair, error = RepairService.accept_request(repair_id, user_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '报修已受理',
        'repair': repair.to_dict()
    })


@repair_bp.route('/<int:repair_id>/assign', methods=['POST'])
@jwt_required()
def assign_repair(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    assigned_to_id = data.get('assigned_to_id')
    
    if not assigned_to_id:
        return jsonify({'message': '请指定维修人员'}), 400
    
    repair, error = RepairService.assign_request(repair_id, assigned_to_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '维修人员已派单',
        'repair': repair.to_dict()
    })


@repair_bp.route('/<int:repair_id>/start', methods=['POST'])
@jwt_required()
def start_repair(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff', 'maintenance']:
        return jsonify({'message': '权限不足'}), 403
    
    repair, error = RepairService.start_repair(repair_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '维修已开始',
        'repair': repair.to_dict()
    })


@repair_bp.route('/<int:repair_id>/complete', methods=['POST'])
@jwt_required()
def complete_repair(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff', 'maintenance']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    actual_cost = data.get('actual_cost')
    remark = data.get('remark')
    
    repair, error = RepairService.complete_repair(repair_id, actual_cost, remark)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '维修已完成，请业主确认',
        'repair': repair.to_dict()
    })


@repair_bp.route('/<int:repair_id>/confirm', methods=['POST'])
@jwt_required()
def confirm_repair(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    repair = RepairService.get_request_by_id(repair_id)
    if not repair:
        return jsonify({'message': '报修记录不存在'}), 404
    
    if repair.owner_id != user_id:
        return jsonify({'message': '仅报修业主可确认'}), 403
    
    data = request.get_json()
    satisfaction_score = data.get('satisfaction_score')
    
    repair, error = RepairService.confirm_repair(repair_id, satisfaction_score)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '维修已确认完成',
        'repair': repair.to_dict()
    })


@repair_bp.route('/<int:repair_id>/images', methods=['GET'])
@jwt_required()
def get_repair_images(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    repair = RepairService.get_request_by_id(repair_id)
    if not repair:
        return jsonify({'message': '报修记录不存在'}), 404
    
    if user.role == 'owner' and repair.owner_id != user_id:
        return jsonify({'message': '无权访问'}), 403
    
    images = RepairService.get_images(repair_id)
    
    return jsonify({
        'images': [img.to_dict() for img in images]
    })


@repair_bp.route('/<int:repair_id>/images', methods=['POST'])
@jwt_required()
def add_repair_image(repair_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    repair = RepairService.get_request_by_id(repair_id)
    if not repair:
        return jsonify({'message': '报修记录不存在'}), 404
    
    if repair.owner_id != user_id and user.role not in ['admin', 'manager', 'staff', 'maintenance']:
        return jsonify({'message': '无权操作'}), 403
    
    data = request.get_json()
    image_url = data.get('image_url')
    image_type = data.get('image_type', 'before')
    
    if not image_url:
        return jsonify({'message': '请提供图片URL'}), 400
    
    image, error = RepairService.add_image(repair_id, image_url, image_type)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '图片上传成功',
        'image': image.to_dict()
    }), 201
