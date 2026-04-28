from datetime import datetime, date, time, timedelta
import io
import base64
from typing import Tuple, Optional

import qrcode
from PIL import Image
from flask import current_app

from app.extensions import db
from app.models import Reservation, Facility, FacilityUsage, Owner, User, Notification, Todo


class ReservationService:
    
    @staticmethod
    def generate_reservation_number():
        today = datetime.now()
        date_prefix = today.strftime('%Y%m%d')
        
        latest = Reservation.query.filter(
            Reservation.reservation_number.like(f'RS{date_prefix}%')
        ).order_by(Reservation.reservation_number.desc()).first()
        
        if latest:
            seq = int(latest.reservation_number[-4:]) + 1
        else:
            seq = 1
        
        return f'RS{date_prefix}{seq:04d}'
    
    @staticmethod
    def generate_qr_code(data: str) -> str:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        return f'data:image/png;base64,{qr_code_base64}'
    
    @staticmethod
    def get_owner_level_priority(owner_id) -> dict:
        owner = Owner.query.filter_by(user_id=owner_id).first()
        if not owner:
            return {'priority': 1, 'reservation_days': 7, 'max_reservations': 2}
        
        level_config = current_app.config.get('OWNER_LEVELS', {})
        return level_config.get(owner.level, level_config.get('normal', {'priority': 1, 'reservation_days': 7, 'max_reservations': 2}))
    
    @staticmethod
    def check_reservation_eligibility(facility_id, owner_id, reservation_date) -> Tuple[bool, Optional[str]]:
        facility = Facility.query.get(facility_id)
        if not facility:
            return False, '设施不存在'
        
        if not facility.is_active:
            return False, '该设施暂不可用'
        
        owner_level = Owner.query.filter_by(user_id=owner_id).first()
        if not owner_level:
            return False, '业主信息不存在'
        
        level_priority = ReservationService.get_owner_level_priority(owner_id)
        max_reservation_days = level_priority['reservation_days']
        
        today = date.today()
        if reservation_date < today:
            return False, '不能预约过去的日期'
        
        days_ahead = (reservation_date - today).days
        if days_ahead > max_reservation_days:
            return False, f'您最多只能提前{max_reservation_days}天预约'
        
        min_level = facility.min_level_required
        level_order = {'normal': 1, 'vip': 2, 'svip': 3}
        if level_order.get(owner_level.level, 1) < level_order.get(min_level, 1):
            return False, f'该设施需要{min_level}等级才能预约'
        
        max_reservations = level_priority['max_reservations']
        active_reservations = Reservation.query.filter(
            Reservation.owner_id == owner_id,
            Reservation.status.in_(['待确认', '已确认', '已签到'])
        ).count()
        
        if active_reservations >= max_reservations:
            return False, f'您当前已有{active_reservations}个活跃预约，最多允许{max_reservations}个'
        
        return True, None
    
    @staticmethod
    def check_time_conflict(facility_id, reservation_date, start_time, end_time, exclude_reservation_id=None):
        reservations = Reservation.query.filter(
            Reservation.facility_id == facility_id,
            Reservation.reservation_date == reservation_date,
            Reservation.status.in_(['已确认', '已签到'])
        )
        
        if exclude_reservation_id:
            reservations = reservations.filter(Reservation.id != exclude_reservation_id)
        
        for reservation in reservations.all():
            if ReservationService.times_overlap(
                start_time, end_time,
                reservation.start_time, reservation.end_time
            ):
                return True, reservation
        
        return False, None
    
    @staticmethod
    def times_overlap(start1, end1, start2, end2):
        return start1 < end2 and start2 < end1
    
    @staticmethod
    def parse_time(time_str) -> Optional[time]:
        if isinstance(time_str, time):
            return time_str
        try:
            if isinstance(time_str, str):
                return datetime.strptime(time_str, '%H:%M').time()
        except ValueError:
            pass
        return None
    
    @staticmethod
    def create_reservation(owner_id, data):
        facility_id = data.get('facility_id')
        reservation_date = data.get('reservation_date')
        start_time_str = data.get('start_time')
        end_time_str = data.get('end_time')
        
        if isinstance(reservation_date, str):
            reservation_date = datetime.strptime(reservation_date, '%Y-%m-%d').date()
        
        start_time = ReservationService.parse_time(start_time_str)
        end_time = ReservationService.parse_time(end_time_str)
        
        if not start_time or not end_time:
            return None, '时间格式错误'
        
        if start_time >= end_time:
            return None, '开始时间必须早于结束时间'
        
        eligible, message = ReservationService.check_reservation_eligibility(
            facility_id, owner_id, reservation_date
        )
        if not eligible:
            return None, message
        
        conflict, conflict_reservation = ReservationService.check_time_conflict(
            facility_id, reservation_date, start_time, end_time
        )
        if conflict:
            return None, f'该时间段已被预约（预约号：{conflict_reservation.reservation_number}）'
        
        facility = Facility.query.get(facility_id)
        
        start_datetime = datetime.combine(reservation_date, start_time)
        end_datetime = datetime.combine(reservation_date, end_time)
        duration_hours = (end_datetime - start_datetime).total_seconds() / 3600
        total_fee = round(facility.fee_per_hour * duration_hours, 2)
        
        reservation_number = ReservationService.generate_reservation_number()
        qr_data = f'reservation:{reservation_number}:{owner_id}:{facility_id}'
        qr_code = ReservationService.generate_qr_code(qr_data)
        
        reservation = Reservation(
            reservation_number=reservation_number,
            owner_id=owner_id,
            facility_id=facility_id,
            reservation_date=reservation_date,
            start_time=start_time,
            end_time=end_time,
            people_count=data.get('people_count', 1),
            status='待确认',
            total_fee=total_fee,
            qr_code=qr_code,
            submit_time=datetime.utcnow()
        )
        
        db.session.add(reservation)
        db.session.commit()
        
        NotificationService.create_notification(
            user_id=owner_id,
            notification_type='预约成功',
            title=f'{facility.name}预约成功',
            content=f'您已成功预约{facility.name}，预约日期：{reservation_date}，时间：{start_time} - {end_time}，预约号：{reservation_number}。',
            related_type='reservation',
            related_id=reservation.id
        )
        
        return reservation, None
    
    @staticmethod
    def get_reservations(owner_id=None, facility_id=None, status=None, date=None, page=1, per_page=20):
        query = Reservation.query
        
        if owner_id:
            query = query.filter_by(owner_id=owner_id)
        if facility_id:
            query = query.filter_by(facility_id=facility_id)
        if status:
            query = query.filter_by(status=status)
        if date:
            if isinstance(date, str):
                date = datetime.strptime(date, '%Y-%m-%d').date()
            query = query.filter_by(reservation_date=date)
        
        pagination = query.order_by(
            Reservation.reservation_date.desc(),
            Reservation.start_time.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def get_reservation_by_id(reservation_id):
        return Reservation.query.get(reservation_id)
    
    @staticmethod
    def confirm_reservation(reservation_id):
        reservation = Reservation.query.get(reservation_id)
        if not reservation:
            return None, '预约记录不存在'
        
        if reservation.status != '待确认':
            return None, '该预约状态不允许确认'
        
        reservation.status = '已确认'
        db.session.commit()
        
        return reservation, None
    
    @staticmethod
    def cancel_reservation(reservation_id, cancel_reason=None):
        reservation = Reservation.query.get(reservation_id)
        if not reservation:
            return None, '预约记录不存在'
        
        if reservation.status not in ['待确认', '已确认']:
            return None, '该预约状态不允许取消'
        
        reservation.status = '已取消'
        reservation.cancel_time = datetime.utcnow()
        reservation.cancel_reason = cancel_reason
        
        db.session.commit()
        
        NotificationService.create_notification(
            user_id=reservation.owner_id,
            notification_type='预约取消',
            title='预约已取消',
            content=f'您的预约{reservation.reservation_number}已取消。原因：{cancel_reason or "未说明"}',
            related_type='reservation',
            related_id=reservation.id
        )
        
        return reservation, None
    
    @staticmethod
    def check_in(reservation_id, check_in_method='qr_code'):
        reservation = Reservation.query.get(reservation_id)
        if not reservation:
            return None, '预约记录不存在'
        
        if reservation.status != '已确认':
            return None, '该预约状态不允许签到'
        
        reservation.status = '已签到'
        reservation.check_in_time = datetime.utcnow()
        
        usage = FacilityUsage(
            reservation_id=reservation_id,
            check_in_time=datetime.utcnow(),
            check_in_method=check_in_method
        )
        
        db.session.add(usage)
        db.session.commit()
        
        return reservation, None
    
    @staticmethod
    def check_out(reservation_id):
        reservation = Reservation.query.get(reservation_id)
        if not reservation:
            return None, '预约记录不存在'
        
        if reservation.status != '已签到':
            return None, '该预约状态不允许签退'
        
        check_in_time = reservation.check_in_time
        check_out_time = datetime.utcnow()
        
        reservation.status = '已完成'
        reservation.check_out_time = check_out_time
        
        if check_in_time:
            duration = (check_out_time - check_in_time).total_seconds() / 60
            reservation.actual_duration = int(duration)
        
        usage = FacilityUsage.query.filter_by(
            reservation_id=reservation_id,
            check_out_time=None
        ).first()
        
        if usage:
            usage.check_out_time = check_out_time
            if check_in_time:
                usage.duration_minutes = int((check_out_time - check_in_time).total_seconds() / 60)
        
        db.session.commit()
        
        return reservation, None
    
    @staticmethod
    def get_facilities(is_active=None, facility_type=None):
        query = Facility.query
        
        if is_active is not None:
            query = query.filter_by(is_active=is_active)
        if facility_type:
            query = query.filter_by(facility_type=facility_type)
        
        return query.order_by(Facility.name).all()
    
    @staticmethod
    def get_facility_by_id(facility_id):
        return Facility.query.get(facility_id)
    
    @staticmethod
    def get_available_time_slots(facility_id, reservation_date):
        if isinstance(reservation_date, str):
            reservation_date = datetime.strptime(reservation_date, '%Y-%m-%d').date()
        
        facility = Facility.query.get(facility_id)
        if not facility:
            return []
        
        open_time = ReservationService.parse_time(facility.open_time)
        close_time = ReservationService.parse_time(facility.close_time)
        
        if not open_time or not close_time:
            return []
        
        reservations = Reservation.query.filter(
            Reservation.facility_id == facility_id,
            Reservation.reservation_date == reservation_date,
            Reservation.status.in_(['已确认', '已签到'])
        ).order_by(Reservation.start_time).all()
        
        booked_slots = [(r.start_time, r.end_time) for r in reservations]
        
        available_slots = []
        current_time = open_time
        
        for slot_start, slot_end in booked_slots:
            if current_time < slot_start:
                available_slots.append({
                    'start_time': current_time.strftime('%H:%M'),
                    'end_time': slot_start.strftime('%H:%M'),
                    'available': True
                })
            current_time = max(current_time, slot_end)
        
        if current_time < close_time:
            available_slots.append({
                'start_time': current_time.strftime('%H:%M'),
                'end_time': close_time.strftime('%H:%M'),
                'available': True
            })
        
        return available_slots
    
    @staticmethod
    def validate_qr_code(qr_data):
        if not qr_data:
            return None, '二维码数据为空', None
        
        parts = qr_data.split(':')
        if len(parts) < 4 or parts[0] != 'reservation':
            return None, '无效的二维码格式', None
        
        reservation_number = parts[1]
        owner_id = int(parts[2]) if len(parts) > 2 else None
        facility_id = int(parts[3]) if len(parts) > 3 else None
        
        reservation = Reservation.query.filter_by(
            reservation_number=reservation_number
        ).first()
        
        if not reservation:
            return None, '预约不存在', None
        
        if reservation.owner_id != owner_id:
            return None, '二维码与预约不匹配', None
        
        if reservation.facility_id != facility_id:
            return None, '设施不匹配', None
        
        today = date.today()
        if reservation.reservation_date != today:
            return None, f'预约日期为{reservation.reservation_date}，今天无法使用', None
        
        now = datetime.now().time()
        start_time = reservation.start_time
        end_time = reservation.end_time
        
        grace_minutes = 30
        from datetime import timedelta
        grace_start = (datetime.combine(today, start_time) - timedelta(minutes=grace_minutes)).time()
        grace_end = (datetime.combine(today, end_time) + timedelta(minutes=grace_minutes)).time()
        
        if now < grace_start:
            return None, f'预约还未开始，预约时间为{start_time}', reservation
        
        if now > grace_end:
            return None, f'预约已过期，预约结束时间为{end_time}', reservation
        
        if reservation.status == '已签到':
            return None, '已签到，请勿重复签到', reservation
        
        if reservation.status == '已完成':
            return None, '预约已完成', reservation
        
        if reservation.status not in ['已确认']:
            return None, f'预约状态异常，当前状态：{reservation.status}', reservation
        
        validation_info = {
            'reservation_number': reservation.reservation_number,
            'owner_id': reservation.owner_id,
            'facility_id': reservation.facility_id,
            'facility_name': reservation.facility.name if reservation.facility else None,
            'reservation_date': str(reservation.reservation_date),
            'start_time': str(reservation.start_time),
            'end_time': str(reservation.end_time),
            'status': reservation.status,
            'can_check_in': True
        }
        
        return reservation, None, validation_info
    
    @staticmethod
    def scan_and_check_in(qr_data, check_in_method='qr_code'):
        reservation, error, info = ReservationService.validate_qr_code(qr_data)
        
        if error and not reservation:
            return None, error, None
        
        if reservation and reservation.status == '已确认':
            result, check_in_error = ReservationService.check_in(reservation.id, check_in_method)
            if check_in_error:
                return None, check_in_error, None
            return result, None, info
        
        return reservation, error, info


from app.services.notification_service import NotificationService
