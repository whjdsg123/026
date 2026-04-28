from datetime import datetime, date, timedelta
from calendar import monthrange
from flask import current_app

from app.extensions import db
from app.models import PropertyFee, FeeFreeze, Owner, Property, Notification, Todo


class FeeService:
    
    @staticmethod
    def calculate_monthly_fee(area, fee_rate=None):
        if fee_rate is None:
            fee_rate = current_app.config['PROPERTY_FEE_PER_SQUARE_METER']
        return round(area * fee_rate, 2)
    
    @staticmethod
    def freeze_monthly_fee(owner_id, property_id, year, month, freeze_type='manual', triggered_by=None, remark=None):
        property_obj = Property.query.get(property_id)
        if not property_obj:
            return None, '房产不存在'
        
        existing_freeze = FeeFreeze.query.filter_by(
            owner_id=owner_id,
            property_id=property_id,
            freeze_year=year,
            freeze_month=month,
            is_active=True
        ).first()
        
        if existing_freeze:
            return existing_freeze, '该月份物业费已冻结'
        
        monthly_fee = FeeService.calculate_monthly_fee(property_obj.area)
        
        freeze = FeeFreeze(
            owner_id=owner_id,
            property_id=property_id,
            freeze_year=year,
            freeze_month=month,
            frozen_amount=monthly_fee,
            freeze_type=freeze_type,
            is_active=True,
            triggered_by=triggered_by,
            remark=remark
        )
        
        owner = Owner.query.get(owner_id)
        if owner:
            if owner.balance < monthly_fee:
                owner.access_allowed = False
        
        db.session.add(freeze)
        db.session.commit()
        
        return freeze, None
    
    @staticmethod
    def batch_freeze_monthly_fees(year, month, triggered_by=None):
        properties = Property.query.filter(
            Property.owner_id.isnot(None),
            Property.status.in_(['已入住', '装修中'])
        ).all()
        
        results = []
        for prop in properties:
            freeze, msg = FeeService.freeze_monthly_fee(
                prop.owner_id, prop.id, year, month, 
                freeze_type='auto', triggered_by=triggered_by,
                remark=f'系统自动冻结{year}年{month}月物业费'
            )
            results.append({
                'property_id': prop.id,
                'success': freeze is not None,
                'message': msg
            })
            
            if freeze:
                existing_fee = PropertyFee.query.filter_by(
                    owner_id=prop.owner_id,
                    property_id=prop.id,
                    fee_year=year,
                    fee_month=month
                ).first()
                
                if not existing_fee:
                    _, last_day = monthrange(year, month)
                    due_date = date(year, month, last_day)
                    
                    fee_record = PropertyFee(
                        owner_id=prop.owner_id,
                        property_id=prop.id,
                        fee_year=year,
                        fee_month=month,
                        base_amount=freeze.frozen_amount,
                        total_amount=freeze.frozen_amount,
                        due_date=due_date
                    )
                    db.session.add(fee_record)
        
        db.session.commit()
        return results
    
    @staticmethod
    def get_owner_outstanding_fees(owner_id):
        fees = PropertyFee.query.filter_by(
            owner_id=owner_id,
            status='待缴费'
        ).filter(PropertyFee.outstanding_amount > 0).all()
        
        total_outstanding = sum(fee.outstanding_amount for fee in fees)
        return fees, total_outstanding
    
    @staticmethod
    def pay_fee(fee_id, amount, payment_method='在线支付', transaction_id=None):
        fee_record = PropertyFee.query.get(fee_id)
        if not fee_record:
            return None, '缴费记录不存在'
        
        if fee_record.status == '已缴清':
            return None, '该月份物业费已缴清'
        
        owner = Owner.query.get(fee_record.owner_id)
        if not owner:
            return None, '业主不存在'
        
        if owner.balance < amount:
            return None, '余额不足'
        
        outstanding = fee_record.outstanding_amount
        if amount > outstanding:
            amount = outstanding
        
        owner.balance -= amount
        fee_record.paid_amount += amount
        fee_record.payment_method = payment_method
        if transaction_id:
            fee_record.transaction_id = transaction_id
        
        if fee_record.paid_amount >= fee_record.total_amount:
            fee_record.status = '已缴清'
            fee_record.payment_date = datetime.utcnow()
            
            freeze = FeeFreeze.query.filter_by(
                owner_id=fee_record.owner_id,
                property_id=fee_record.property_id,
                freeze_year=fee_record.fee_year,
                freeze_month=fee_record.fee_month,
                is_active=True
            ).first()
            
            if freeze:
                freeze.is_active = False
                freeze.release_date = datetime.utcnow()
            
            _, total_outstanding = FeeService.get_owner_outstanding_fees(owner.id)
            if total_outstanding <= 0:
                owner.access_allowed = True
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        NotificationService.create_notification(
            user_id=owner.user_id,
            notification_type='缴费成功',
            title='物业费缴费成功',
            content=f'您已成功缴纳{fee_record.fee_year}年{fee_record.fee_month}月物业费¥{amount}元',
            related_type='property_fee',
            related_id=fee_record.id
        )
        
        return fee_record, None
    
    @staticmethod
    def check_access_allowed(owner_id):
        owner = Owner.query.get(owner_id)
        if not owner:
            return False, '业主不存在'
        
        if not owner.access_allowed:
            _, total_outstanding = FeeService.get_owner_outstanding_fees(owner_id)
            if total_outstanding > 0:
                return False, f'存在欠款¥{total_outstanding}元，禁止门禁通行'
        
        return owner.access_allowed, None
    
    @staticmethod
    def get_fee_records(owner_id=None, property_id=None, year=None, month=None, status=None, page=1, per_page=20):
        query = PropertyFee.query
        
        if owner_id:
            query = query.filter_by(owner_id=owner_id)
        if property_id:
            query = query.filter_by(property_id=property_id)
        if year:
            query = query.filter_by(fee_year=year)
        if month:
            query = query.filter_by(fee_month=month)
        if status:
            query = query.filter_by(status=status)
        
        pagination = query.order_by(
            PropertyFee.fee_year.desc(),
            PropertyFee.fee_month.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def send_due_reminders(days_before=7):
        today = date.today()
        reminder_date = today + timedelta(days=days_before)
        
        due_fees = PropertyFee.query.filter(
            PropertyFee.due_date == reminder_date,
            PropertyFee.status == '待缴费'
        ).all()
        
        from app.services.notification_service import NotificationService
        from app.services.todo_service import TodoService
        
        for fee in due_fees:
            owner = Owner.query.get(fee.owner_id)
            if owner:
                NotificationService.create_notification(
                    user_id=owner.user_id,
                    notification_type='催缴通知',
                    title='物业费催缴通知',
                    content=f'您的{fee.fee_year}年{fee.fee_month}月物业费¥{fee.total_amount}元将于{fee.due_date}到期，请及时缴费。',
                    related_type='property_fee',
                    related_id=fee.id,
                    send_method='email'
                )
                
                TodoService.create_todo(
                    user_id=owner.user_id,
                    title=f'缴纳{fee.fee_year}年{fee.fee_month}月物业费',
                    description=f'应缴金额：¥{fee.total_amount}元，到期日期：{fee.due_date}',
                    priority='high',
                    due_date=fee.due_date,
                    related_type='property_fee',
                    related_id=fee.id
                )
        
        return len(due_fees)
