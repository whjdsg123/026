from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime

from app.extensions import db
from app.models import User, Owner, Complaint
from app.services import ComplaintService, NotificationService, TodoService

complaint_bp = Blueprint('complaint', __name__)


@complaint_bp.route('', methods=['GET'])
@jwt_required()
def get_complaints():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    submitter_id = None
    if user.role == 'owner':
        submitter_id = user_id
    
    status = request.args.get('status')
    complaint_type = request.args.get('complaint_type')
    
    pagination = ComplaintService.get_complaints(
        submitter_id=submitter_id,
        status=status,
        complaint_type=complaint_type,
        page=page,
        per_page=per_page
    )
    
    return jsonify({
        'complaints': [c.to_dict() for c in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@complaint_bp.route('/<int:complaint_id>', methods=['GET'])
@jwt_required()
def get_complaint(complaint_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        return jsonify({'message': '投诉记录不存在'}), 404
    
    if user.role == 'owner' and complaint.submitter_id != user_id:
        return jsonify({'message': '无权访问该投诉记录'}), 403
    
    return jsonify(complaint.to_dict())


@complaint_bp.route('', methods=['POST'])
@jwt_required()
def create_complaint():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    data = request.get_json()
    
    complaint, error = ComplaintService.create_complaint(user_id, data)
    
    if error:
        return jsonify({'message': error}), 400
    
    result = complaint.to_dict()
    if complaint.is_duplicate:
        result['warning'] = '检测到疑似重复投诉，已标记为疑似重复'
    
    return jsonify({
        'message': '投诉/建议已提交',
        'complaint': result
    }), 201


@complaint_bp.route('/<int:complaint_id>/review', methods=['POST'])
@jwt_required()
def review_complaint(complaint_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    approve = data.get('approve', True)
    remark = data.get('remark')
    
    complaint, error = ComplaintService.review_complaint(complaint_id, user_id, approve, remark)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '审核完成',
        'complaint': complaint.to_dict()
    })


@complaint_bp.route('/<int:complaint_id>/assign', methods=['POST'])
@jwt_required()
def assign_complaint(complaint_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    handler_id = data.get('handler_id')
    
    if not handler_id:
        return jsonify({'message': '请指定处理人'}), 400
    
    complaint, error = ComplaintService.assign_handler(complaint_id, handler_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '处理人已分配',
        'complaint': complaint.to_dict()
    })


@complaint_bp.route('/<int:complaint_id>/complete', methods=['POST'])
@jwt_required()
def complete_complaint(complaint_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        return jsonify({'message': '投诉记录不存在'}), 404
    
    if user.role not in ['admin', 'manager'] and complaint.handler_id != user_id:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    handle_result = data.get('handle_result')
    
    if not handle_result:
        return jsonify({'message': '请提供处理结果'}), 400
    
    complaint, error = ComplaintService.complete_complaint(complaint_id, handle_result)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '处理已完成，请业主确认',
        'complaint': complaint.to_dict()
    })


@complaint_bp.route('/<int:complaint_id>/confirm', methods=['POST'])
@jwt_required()
def confirm_complaint(complaint_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        return jsonify({'message': '投诉记录不存在'}), 404
    
    if complaint.submitter_id != user_id:
        return jsonify({'message': '仅投诉提交者可确认'}), 403
    
    data = request.get_json()
    satisfaction_score = data.get('satisfaction_score')
    
    complaint, error = ComplaintService.confirm_complaint(complaint_id, satisfaction_score)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '投诉已确认完成',
        'complaint': complaint.to_dict()
    })


@complaint_bp.route('/check-duplicate', methods=['POST'])
@jwt_required()
def check_duplicate():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    data = request.get_json()
    title = data.get('title', '')
    content = data.get('content', '')
    threshold = data.get('threshold', 0.7)
    
    is_duplicate, duplicate_of_id = ComplaintService.check_duplicate(
        title, content, user_id, threshold
    )
    
    duplicate_complaint = None
    if duplicate_of_id:
        duplicate = ComplaintService.get_complaint_by_id(duplicate_of_id)
        if duplicate:
            duplicate_complaint = {
                'id': duplicate.id,
                'complaint_number': duplicate.complaint_number,
                'title': duplicate.title,
                'status': duplicate.status,
                'submit_time': duplicate.submit_time.isoformat() if duplicate.submit_time else None
            }
    
    return jsonify({
        'is_duplicate': is_duplicate,
        'duplicate_of': duplicate_complaint
    })


@complaint_bp.route('/merge', methods=['POST'])
@jwt_required()
def merge_complaints():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager']:
        return jsonify({'message': '权限不足'}), 403
    
    data = request.get_json()
    target_id = data.get('target_id')
    source_ids = data.get('source_ids', [])
    
    if not target_id or not source_ids:
        return jsonify({'message': '请提供目标投诉ID和源投诉ID列表'}), 400
    
    target, error = ComplaintService.merge_complaints(target_id, source_ids)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '投诉合并成功',
        'target_complaint': target.to_dict()
    })
