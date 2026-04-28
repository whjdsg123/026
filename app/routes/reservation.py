from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, date

from app.extensions import db
from app.models import User, Owner, Facility, Reservation
from app.services import ReservationService, NotificationService

reservation_bp = Blueprint('reservation', __name__)


@reservation_bp.route('/facilities', methods=['GET'])
@jwt_required()
def get_facilities():
    is_active = request.args.get('is_active')
    facility_type = request.args.get('facility_type')
    
    if is_active is not None:
        is_active = is_active.lower() == 'true'
    
    facilities = ReservationService.get_facilities(
        is_active=is_active,
        facility_type=facility_type
    )
    
    return jsonify({
        'facilities': [f.to_dict() for f in facilities]
    })


@reservation_bp.route('/facilities/<int:facility_id>', methods=['GET'])
@jwt_required()
def get_facility(facility_id):
    facility = ReservationService.get_facility_by_id(facility_id)
    
    if not facility:
        return jsonify({'message': '设施不存在'}), 404
    
    return jsonify(facility.to_dict())


@reservation_bp.route('/facilities/<int:facility_id>/available-slots', methods=['GET'])
@jwt_required()
def get_available_slots(facility_id):
    date_str = request.args.get('date')
    
    if not date_str:
        return jsonify({'message': '请提供日期'}), 400
    
    try:
        reservation_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'message': '日期格式错误，请使用YYYY-MM-DD格式'}), 400
    
    slots = ReservationService.get_available_time_slots(facility_id, reservation_date)
    
    return jsonify({
        'facility_id': facility_id,
        'date': date_str,
        'available_slots': slots
    })


@reservation_bp.route('', methods=['GET'])
@jwt_required()
def get_reservations():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    owner_id = None
    if user.role == 'owner':
        owner_id = user_id
    
    facility_id = request.args.get('facility_id', type=int)
    status = request.args.get('status')
    date_str = request.args.get('date')
    
    pagination = ReservationService.get_reservations(
        owner_id=owner_id,
        facility_id=facility_id,
        status=status,
        date=date_str,
        page=page,
        per_page=per_page
    )
    
    return jsonify({
        'reservations': [r.to_dict() for r in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@reservation_bp.route('/<int:reservation_id>', methods=['GET'])
@jwt_required()
def get_reservation(reservation_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    reservation = ReservationService.get_reservation_by_id(reservation_id)
    if not reservation:
        return jsonify({'message': '预约记录不存在'}), 404
    
    if user.role == 'owner' and reservation.owner_id != user_id:
        return jsonify({'message': '无权访问该预约记录'}), 403
    
    result = reservation.to_dict()
    result['usage_records'] = [u.to_dict() for u in reservation.usage_records]
    
    return jsonify(result)


@reservation_bp.route('', methods=['POST'])
@jwt_required()
def create_reservation():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role != 'owner':
        return jsonify({'message': '仅业主可预约设施'}), 403
    
    data = request.get_json()
    
    reservation, error = ReservationService.create_reservation(user_id, data)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '预约成功',
        'reservation': reservation.to_dict()
    }), 201


@reservation_bp.route('/<int:reservation_id>/confirm', methods=['POST'])
@jwt_required()
def confirm_reservation(reservation_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role not in ['admin', 'manager', 'staff']:
        return jsonify({'message': '权限不足'}), 403
    
    reservation, error = ReservationService.confirm_reservation(reservation_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '预约已确认',
        'reservation': reservation.to_dict()
    })


@reservation_bp.route('/<int:reservation_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_reservation(reservation_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    reservation = ReservationService.get_reservation_by_id(reservation_id)
    if not reservation:
        return jsonify({'message': '预约记录不存在'}), 404
    
    if user.role == 'owner' and reservation.owner_id != user_id:
        return jsonify({'message': '无权取消该预约'}), 403
    
    data = request.get_json() or {}
    cancel_reason = data.get('cancel_reason')
    
    reservation, error = ReservationService.cancel_reservation(reservation_id, cancel_reason)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '预约已取消',
        'reservation': reservation.to_dict()
    })


@reservation_bp.route('/<int:reservation_id>/check-in', methods=['POST'])
@jwt_required()
def check_in(reservation_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    reservation = ReservationService.get_reservation_by_id(reservation_id)
    if not reservation:
        return jsonify({'message': '预约记录不存在'}), 404
    
    if user.role == 'owner' and reservation.owner_id != user_id:
        return jsonify({'message': '无权操作该预约'}), 403
    
    data = request.get_json() or {}
    check_in_method = data.get('check_in_method', 'qr_code')
    
    reservation, error = ReservationService.check_in(reservation_id, check_in_method)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '签到成功',
        'reservation': reservation.to_dict()
    })


@reservation_bp.route('/<int:reservation_id>/check-out', methods=['POST'])
@jwt_required()
def check_out(reservation_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    reservation = ReservationService.get_reservation_by_id(reservation_id)
    if not reservation:
        return jsonify({'message': '预约记录不存在'}), 404
    
    if user.role == 'owner' and reservation.owner_id != user_id:
        return jsonify({'message': '无权操作该预约'}), 403
    
    reservation, error = ReservationService.check_out(reservation_id)
    
    if error:
        return jsonify({'message': error}), 400
    
    return jsonify({
        'message': '签退成功',
        'reservation': reservation.to_dict()
    })


@reservation_bp.route('/owner-level', methods=['GET'])
@jwt_required()
def get_owner_level():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.role != 'owner':
        return jsonify({'message': '仅业主可查询等级'}), 403
    
    owner = Owner.query.filter_by(user_id=user_id).first()
    if not owner:
        return jsonify({'message': '业主信息不存在'}), 404
    
    level_config = ReservationService.get_owner_level_priority(user_id)
    
    return jsonify({
        'level': owner.level,
        'priority': level_config.get('priority'),
        'reservation_days': level_config.get('reservation_days'),
        'max_reservations': level_config.get('max_reservations')
    })


@reservation_bp.route('/scan/validate', methods=['POST'])
def validate_qr_code():
    data = request.get_json() or {}
    qr_data = data.get('qr_data')
    
    if not qr_data:
        return jsonify({'message': '请提供二维码数据'}), 400
    
    reservation, error, validation_info = ReservationService.validate_qr_code(qr_data)
    
    result = {
        'valid': reservation is not None and error is None,
        'error': error
    }
    
    if validation_info:
        result['validation_info'] = validation_info
    
    if reservation:
        result['reservation'] = reservation.to_dict()
    
    status_code = 200 if (reservation is not None or not error) else 400
    if error and '预约还未开始' in error:
        status_code = 200
    elif error and '预约已过期' in error:
        status_code = 200
    elif error and '已签到' in error:
        status_code = 200
    
    return jsonify(result), status_code


@reservation_bp.route('/scan/check-in', methods=['POST'])
def scan_check_in():
    data = request.get_json() or {}
    qr_data = data.get('qr_data')
    
    if not qr_data:
        return jsonify({'message': '请提供二维码数据'}), 400
    
    reservation, error, info = ReservationService.scan_and_check_in(qr_data)
    
    if error and not reservation:
        return jsonify({'message': error}), 400
    
    result = {
        'success': reservation is not None and error is None,
        'message': '签到成功' if (reservation and not error) else error
    }
    
    if info:
        result['validation_info'] = info
    
    if reservation:
        result['reservation'] = reservation.to_dict()
    
    return jsonify(result)
