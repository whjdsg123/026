from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.models import User
from app.services import NotificationService, TodoService

notification_bp = Blueprint('notification', __name__)


@notification_bp.route('', methods=['GET'])
@jwt_required()
def get_notifications():
    user_id = get_jwt_identity()
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    is_read = request.args.get('is_read')
    notification_type = request.args.get('notification_type')
    
    if is_read is not None:
        is_read = is_read.lower() == 'true'
    
    pagination = NotificationService.get_notifications(
        user_id=user_id,
        is_read=is_read,
        notification_type=notification_type,
        page=page,
        per_page=per_page
    )
    
    unread_count = NotificationService.get_unread_count(user_id)
    
    return jsonify({
        'notifications': [n.to_dict() for n in pagination.items],
        'unread_count': unread_count,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@notification_bp.route('/<int:notification_id>/read', methods=['POST'])
@jwt_required()
def mark_as_read(notification_id):
    user_id = get_jwt_identity()
    
    notification, error = NotificationService.mark_as_read(notification_id)
    
    if error:
        return jsonify({'message': error}), 404
    
    if notification.user_id != user_id:
        return jsonify({'message': '无权操作该通知'}), 403
    
    return jsonify({
        'message': '已标记为已读',
        'notification': notification.to_dict()
    })


@notification_bp.route('/read-all', methods=['POST'])
@jwt_required()
def mark_all_as_read():
    user_id = get_jwt_identity()
    
    count = NotificationService.mark_all_as_read(user_id)
    
    return jsonify({
        'message': f'已标记{count}条通知为已读'
    })


@notification_bp.route('/unread-count', methods=['GET'])
@jwt_required()
def get_unread_count():
    user_id = get_jwt_identity()
    
    count = NotificationService.get_unread_count(user_id)
    
    return jsonify({
        'unread_count': count
    })


@notification_bp.route('/todos', methods=['GET'])
@jwt_required()
def get_todos():
    user_id = get_jwt_identity()
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    priority = request.args.get('priority')
    
    pagination = TodoService.get_todos(
        user_id=user_id,
        status=status,
        priority=priority,
        page=page,
        per_page=per_page
    )
    
    pending_count = TodoService.get_pending_count(user_id)
    
    return jsonify({
        'todos': [t.to_dict() for t in pagination.items],
        'pending_count': pending_count,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@notification_bp.route('/todos', methods=['POST'])
@jwt_required()
def create_todo():
    user_id = get_jwt_identity()
    
    data = request.get_json()
    title = data.get('title')
    
    if not title:
        return jsonify({'message': '请提供待办标题'}), 400
    
    todo = TodoService.create_todo(
        user_id=user_id,
        title=title,
        description=data.get('description'),
        priority=data.get('priority', 'normal'),
        due_date=data.get('due_date'),
        related_type=data.get('related_type'),
        related_id=data.get('related_id')
    )
    
    return jsonify({
        'message': '待办已创建',
        'todo': todo.to_dict()
    }), 201


@notification_bp.route('/todos/<int:todo_id>', methods=['PUT'])
@jwt_required()
def update_todo(todo_id):
    user_id = get_jwt_identity()
    
    data = request.get_json()
    
    todo, error = TodoService.update_todo(todo_id, data)
    
    if error:
        return jsonify({'message': error}), 404
    
    return jsonify({
        'message': '待办已更新',
        'todo': todo.to_dict()
    })


@notification_bp.route('/todos/<int:todo_id>/complete', methods=['POST'])
@jwt_required()
def complete_todo(todo_id):
    user_id = get_jwt_identity()
    
    todo, error = TodoService.complete_todo(todo_id)
    
    if error:
        return jsonify({'message': error}), 404
    
    return jsonify({
        'message': '待办已完成',
        'todo': todo.to_dict()
    })


@notification_bp.route('/todos/<int:todo_id>', methods=['DELETE'])
@jwt_required()
def delete_todo(todo_id):
    user_id = get_jwt_identity()
    
    todo, error = TodoService.delete_todo(todo_id)
    
    if error:
        return jsonify({'message': error}), 404
    
    return jsonify({
        'message': '待办已删除'
    })


@notification_bp.route('/todos/pending-count', methods=['GET'])
@jwt_required()
def get_pending_todo_count():
    user_id = get_jwt_identity()
    
    count = TodoService.get_pending_count(user_id)
    
    return jsonify({
        'pending_count': count
    })
