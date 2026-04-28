from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from datetime import timedelta

from app.extensions import db
from app.models import User, Owner
from app.services import NotificationService

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    
    if User.query.filter_by(username=data.get('username')).first():
        return jsonify({'message': '用户名已存在'}), 400
    
    if User.query.filter_by(email=data.get('email')).first():
        return jsonify({'message': '邮箱已被注册'}), 400
    
    user = User(
        username=data.get('username'),
        email=data.get('email'),
        role=data.get('role', 'owner')
    )
    user.set_password(data.get('password'))
    
    db.session.add(user)
    db.session.flush()
    
    if user.role == 'owner':
        owner = Owner(
            user_id=user.id,
            full_name=data.get('full_name', ''),
            phone=data.get('phone'),
            level=data.get('level', 'normal')
        )
        db.session.add(owner)
    
    db.session.commit()
    
    access_token = create_access_token(
        identity=user.id,
        expires_delta=timedelta(hours=24)
    )
    
    return jsonify({
        'message': '注册成功',
        'access_token': access_token,
        'user': user.to_dict()
    }), 201


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    
    user = User.query.filter_by(username=data.get('username')).first()
    
    if not user or not user.check_password(data.get('password')):
        return jsonify({'message': '用户名或密码错误'}), 401
    
    if not user.is_active:
        return jsonify({'message': '账户已被禁用'}), 403
    
    access_token = create_access_token(
        identity=user.id,
        expires_delta=timedelta(hours=24)
    )
    
    return jsonify({
        'message': '登录成功',
        'access_token': access_token,
        'user': user.to_dict()
    })


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    profile = user.to_dict()
    
    if user.role == 'owner':
        owner = Owner.query.filter_by(user_id=user.id).first()
        if owner:
            profile['owner_profile'] = owner.to_dict()
    
    return jsonify(profile)


@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    data = request.get_json()
    
    if data.get('email') and data.get('email') != user.email:
        if User.query.filter_by(email=data.get('email')).first():
            return jsonify({'message': '邮箱已被使用'}), 400
    
    if data.get('password'):
        user.set_password(data.get('password'))
    
    for key in ['email']:
        if key in data:
            setattr(user, key, data[key])
    
    if user.role == 'owner' and 'owner_profile' in data:
        owner = Owner.query.filter_by(user_id=user.id).first()
        if owner:
            owner_data = data['owner_profile']
            for key in ['full_name', 'phone', 'id_card', 'address']:
                if key in owner_data:
                    setattr(owner, key, owner_data[key])
    
    db.session.commit()
    
    return jsonify({'message': '更新成功', 'user': user.to_dict()})


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    data = request.get_json()
    
    if not user.check_password(data.get('old_password')):
        return jsonify({'message': '原密码错误'}), 400
    
    user.set_password(data.get('new_password'))
    db.session.commit()
    
    NotificationService.create_notification(
        user_id=user.id,
        notification_type='安全提醒',
        title='密码已修改',
        content='您的账户密码已成功修改。如非本人操作，请及时联系管理员。'
    )
    
    return jsonify({'message': '密码修改成功'})
