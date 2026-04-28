from datetime import datetime, date
from calendar import monthrange
from flask import current_app

from app.extensions import db
from app.models import Property, PropertyProcess, Owner, PropertyFee, FeeFreeze


class PropertyService:
    
    @staticmethod
    def create_property(data):
        property_number = data.get('property_number')
        if Property.query.filter_by(property_number=property_number).first():
            return None, '房产编号已存在'
        
        property_obj = Property(
            property_number=property_number,
            building=data.get('building'),
            unit=data.get('unit'),
            floor=data.get('floor'),
            room_number=data.get('room_number'),
            area=data.get('area'),
            property_type=data.get('property_type', '住宅'),
            owner_id=data.get('owner_id'),
            status=data.get('status', '空置')
        )
        
        db.session.add(property_obj)
        db.session.commit()
        
        return property_obj, None
    
    @staticmethod
    def get_property_by_id(property_id):
        return Property.query.get(property_id)
    
    @staticmethod
    def get_properties(filters=None, page=1, per_page=20):
        query = Property.query
        
        if filters:
            if filters.get('building'):
                query = query.filter(Property.building == filters['building'])
            if filters.get('unit'):
                query = query.filter(Property.unit == filters['unit'])
            if filters.get('status'):
                query = query.filter(Property.status == filters['status'])
            if filters.get('owner_id'):
                query = query.filter(Property.owner_id == filters['owner_id'])
        
        pagination = query.order_by(Property.property_number).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return pagination
    
    @staticmethod
    def update_property(property_id, data):
        property_obj = Property.query.get(property_id)
        if not property_obj:
            return None, '房产不存在'
        
        for key, value in data.items():
            if hasattr(property_obj, key) and key not in ['id', 'created_at']:
                setattr(property_obj, key, value)
        
        db.session.commit()
        return property_obj, None
    
    @staticmethod
    def start_process(property_id, process_type, data):
        property_obj = Property.query.get(property_id)
        if not property_obj:
            return None, '房产不存在'
        
        active_processes = PropertyProcess.query.filter_by(
            property_id=property_id,
            process_type=process_type
        ).filter(PropertyProcess.status.notin_(['已完成', '已取消'])).first()
        
        if active_processes:
            return None, '该类型流程已有进行中的记录'
        
        process = PropertyProcess(
            property_id=property_id,
            process_type=process_type,
            status='待处理',
            description=data.get('description'),
            submit_date=datetime.utcnow()
        )
        
        if process_type == '交付':
            property_obj.status = '待交付'
        elif process_type == '装修':
            property_obj.status = '装修中'
        elif process_type == '退租':
            property_obj.status = '待退租'
        
        db.session.add(process)
        db.session.commit()
        
        return process, None
    
    @staticmethod
    def approve_process(process_id, approval_by, approval_remark=None, approve=True):
        process = PropertyProcess.query.get(process_id)
        if not process:
            return None, '流程不存在'
        
        if process.status != '待处理':
            return None, '流程状态不允许审核'
        
        process.approval_by = approval_by
        process.approval_date = datetime.utcnow()
        process.approval_remark = approval_remark
        
        if approve:
            process.status = '处理中'
            process.start_date = datetime.utcnow()
        else:
            process.status = '已拒绝'
        
        db.session.commit()
        return process, None
    
    @staticmethod
    def complete_process(process_id, data=None):
        process = PropertyProcess.query.get(process_id)
        if not process:
            return None, '流程不存在'
        
        if process.status != '处理中':
            return None, '该流程状态不允许完成'
        
        process.status = '已完成'
        process.end_date = datetime.utcnow()
        
        property_obj = process.property
        owner = property_obj.owner if property_obj else None
        
        if process.process_type == '交付':
            property_obj.status = '已入住'
            property_obj.delivery_date = date.today()
            
            if owner:
                PropertyService._handle_delivery_fee(property_obj, owner, process)
                
        elif process.process_type == '装修':
            property_obj.status = '已入住'
            
        elif process.process_type == '退租':
            if owner:
                PropertyService._handle_checkout_fee(property_obj, owner, process)
            
            property_obj.status = '已空置'
            property_obj.owner_id = None
        
        db.session.commit()
        return process, None
    
    @staticmethod
    def _handle_delivery_fee(property_obj, owner, process):
        from app.services import FeeService, NotificationService
        
        today = date.today()
        year = today.year
        month = today.month
        
        _, last_day = monthrange(year, month)
        days_in_month = last_day
        remaining_days = last_day - today.day + 1
        
        monthly_fee = FeeService.calculate_monthly_fee(property_obj.area)
        daily_fee = monthly_fee / days_in_month
        prorated_fee = round(daily_fee * remaining_days, 2)
        
        freeze = FeeFreeze(
            owner_id=owner.id,
            property_id=property_obj.id,
            freeze_year=year,
            freeze_month=month,
            frozen_amount=prorated_fee,
            freeze_type='auto',
            is_active=True,
            remark=f'房产交付自动冻结，按天计算（{remaining_days}天）'
        )
        db.session.add(freeze)
        
        due_date = date(year, month, last_day)
        fee_record = PropertyFee(
            owner_id=owner.id,
            property_id=property_obj.id,
            fee_year=year,
            fee_month=month,
            base_amount=prorated_fee,
            total_amount=prorated_fee,
            status='待缴费',
            due_date=due_date
        )
        db.session.add(fee_record)
        
        if owner.balance < prorated_fee:
            owner.access_allowed = False
        
        NotificationService.create_notification(
            user_id=owner.user_id,
            notification_type='费用提醒',
            title='房产交付费用提醒',
            content=f'您的房产{property_obj.property_number}已交付完成。'
                    f'本月物业费按天计算：{prorated_fee}元（剩余{remaining_days}天），'
                    f'请于{due_date}前完成缴费。',
            related_type='property_fee',
            related_id=fee_record.id
        )
    
    @staticmethod
    def _handle_checkout_fee(property_obj, owner, process):
        from app.services import FeeService, NotificationService
        
        today = date.today()
        year = today.year
        month = today.month
        
        existing_fees = PropertyFee.query.filter_by(
            owner_id=owner.id,
            property_id=property_obj.id,
            status='待缴费'
        ).all()
        
        for fee in existing_fees:
            if fee.fee_year == year and fee.fee_month == month:
                _, last_day = monthrange(year, month)
                daily_fee = fee.base_amount / last_day
                used_days = today.day
                actual_fee = round(daily_fee * used_days, 2)
                
                fee.base_amount = actual_fee
                fee.total_amount = actual_fee
                fee.due_date = today
                
                freezes = FeeFreeze.query.filter_by(
                    owner_id=owner.id,
                    property_id=property_obj.id,
                    freeze_year=year,
                    freeze_month=month,
                    is_active=True
                ).all()
                
                for freeze in freezes:
                    freeze.frozen_amount = actual_fee
            else:
                fee.status = '已取消'
        
        total_outstanding = sum(
            f.outstanding_amount for f in existing_fees if f.status == '待缴费'
        )
        
        NotificationService.create_notification(
            user_id=owner.user_id,
            notification_type='退租结算',
            title='房产退租结算',
            content=f'您的房产{property_obj.property_number}已退租。'
                    f'请结清所有未付费用（总计：{total_outstanding}元）。',
            related_type='property_process',
            related_id=process.id
        )
        
        if total_outstanding > 0:
            owner.access_allowed = False
    
    @staticmethod
    def get_processes(property_id, process_type=None):
        query = PropertyProcess.query.filter_by(property_id=property_id)
        
        if process_type:
            query = query.filter_by(process_type=process_type)
        
        return query.order_by(PropertyProcess.submit_date.desc()).all()
    
    @staticmethod
    def assign_owner(property_id, owner_id):
        property_obj = Property.query.get(property_id)
        if not property_obj:
            return None, '房产不存在'
        
        owner = Owner.query.get(owner_id)
        if not owner:
            return None, '业主不存在'
        
        property_obj.owner_id = owner_id
        db.session.commit()
        
        return property_obj, None
