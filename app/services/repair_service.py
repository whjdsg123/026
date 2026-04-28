from datetime import datetime
from flask import current_app

from app.extensions import db
from app.models import RepairRequest, RepairImage, User, Property


class RepairService:
    
    @staticmethod
    def create_request(owner_id, data):
        property_obj = Property.query.get(data.get('property_id'))
        if not property_obj:
            return None, '房产不存在'
        
        repair_request = RepairRequest(
            owner_id=owner_id,
            property_id=data.get('property_id'),
            repair_type=data.get('repair_type'),
            title=data.get('title'),
            description=data.get('description'),
            priority=data.get('priority', '普通'),
            submit_time=datetime.utcnow()
        )
        
        db.session.add(repair_request)
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        from app.services.todo_service import TodoService
        
        NotificationService.create_notification(
            user_id=owner_id,
            notification_type='报修提交',
            title='报修申请已提交',
            content=f'您的报修申请"[{repair_request.repair_type}] {repair_request.title}"已成功提交，我们将尽快处理。',
            related_type='repair',
            related_id=repair_request.id
        )
        
        TodoService.create_todo_for_staff(
            title=f'新报修待受理：{repair_request.title}',
            description=f'报修类型：{repair_request.repair_type}，详情：{repair_request.description}',
            priority='high' if repair_request.priority == '紧急' else 'normal',
            related_type='repair',
            related_id=repair_request.id
        )
        
        return repair_request, None
    
    @staticmethod
    def get_requests(owner_id=None, status=None, priority=None, assigned_to=None, page=1, per_page=20):
        query = RepairRequest.query
        
        if owner_id:
            query = query.filter_by(owner_id=owner_id)
        if status:
            query = query.filter_by(status=status)
        if priority:
            query = query.filter_by(priority=priority)
        if assigned_to:
            query = query.filter_by(assigned_to_id=assigned_to)
        
        pagination = query.order_by(
            RepairRequest.submit_time.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def get_request_by_id(request_id):
        return RepairRequest.query.get(request_id)
    
    @staticmethod
    def accept_request(request_id, staff_id):
        repair_request = RepairRequest.query.get(request_id)
        if not repair_request:
            return None, '报修记录不存在'
        
        if repair_request.status != '待受理':
            return None, '该报修已被处理'
        
        repair_request.status = '已受理'
        repair_request.accept_time = datetime.utcnow()
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        
        NotificationService.create_notification(
            user_id=repair_request.owner_id,
            notification_type='报修受理',
            title='报修申请已受理',
            content=f'您的报修申请"[{repair_request.repair_type}] {repair_request.title}"已被受理，维修人员将尽快与您联系。',
            related_type='repair',
            related_id=repair_request.id
        )
        
        return repair_request, None
    
    @staticmethod
    def assign_request(request_id, assigned_to_id):
        repair_request = RepairRequest.query.get(request_id)
        if not repair_request:
            return None, '报修记录不存在'
        
        assigned_user = User.query.get(assigned_to_id)
        if not assigned_user:
            return None, '维修人员不存在'
        
        repair_request.assigned_to_id = assigned_to_id
        repair_request.assign_time = datetime.utcnow()
        if repair_request.status == '已受理':
            repair_request.status = '维修中'
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        from app.services.todo_service import TodoService
        
        NotificationService.create_notification(
            user_id=repair_request.owner_id,
            notification_type='派单通知',
            title='维修人员已派单',
            content=f'您的报修申请"[{repair_request.repair_type}] {repair_request.title}"已派单给维修人员，将尽快上门维修。',
            related_type='repair',
            related_id=repair_request.id
        )
        
        NotificationService.create_notification(
            user_id=assigned_to_id,
            notification_type='新派单',
            title='您有新的维修任务',
            content=f'新派单：{repair_request.title}，请及时上门维修。',
            related_type='repair',
            related_id=repair_request.id
        )
        
        TodoService.create_todo(
            user_id=assigned_to_id,
            title=f'维修任务：{repair_request.title}',
            description=f'报修类型：{repair_request.repair_type}，请尽快上门维修。',
            priority='high' if repair_request.priority == '紧急' else 'normal',
            related_type='repair',
            related_id=repair_request.id
        )
        
        return repair_request, None
    
    @staticmethod
    def start_repair(request_id):
        repair_request = RepairRequest.query.get(request_id)
        if not repair_request:
            return None, '报修记录不存在'
        
        if repair_request.status not in ['已受理', '维修中']:
            return None, '该报修状态不允许开始维修'
        
        repair_request.status = '维修中'
        repair_request.start_time = datetime.utcnow()
        
        db.session.commit()
        return repair_request, None
    
    @staticmethod
    def complete_repair(request_id, actual_cost=None, remark=None):
        repair_request = RepairRequest.query.get(request_id)
        if not repair_request:
            return None, '报修记录不存在'
        
        if repair_request.status != '维修中':
            return None, '该报修状态不允许完成'
        
        repair_request.status = '待确认'
        repair_request.complete_time = datetime.utcnow()
        if actual_cost is not None:
            repair_request.actual_cost = actual_cost
        if remark:
            repair_request.remark = remark
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        
        NotificationService.create_notification(
            user_id=repair_request.owner_id,
            notification_type='维修完成',
            title='维修已完成，请确认',
            content=f'您的报修申请"[{repair_request.repair_type}] {repair_request.title}"已完成，请确认维修结果。',
            related_type='repair',
            related_id=repair_request.id
        )
        
        return repair_request, None
    
    @staticmethod
    def confirm_repair(request_id, satisfaction_score=None):
        repair_request = RepairRequest.query.get(request_id)
        if not repair_request:
            return None, '报修记录不存在'
        
        if repair_request.status != '待确认':
            return None, '该报修状态不允许确认'
        
        repair_request.status = '已完成'
        repair_request.owner_confirmation = True
        repair_request.confirmation_time = datetime.utcnow()
        if satisfaction_score is not None:
            repair_request.satisfaction_score = satisfaction_score
        
        db.session.commit()
        
        return repair_request, None
    
    @staticmethod
    def add_image(request_id, image_url, image_type='before'):
        repair_request = RepairRequest.query.get(request_id)
        if not repair_request:
            return None, '报修记录不存在'
        
        image = RepairImage(
            repair_request_id=request_id,
            image_url=image_url,
            image_type=image_type
        )
        
        db.session.add(image)
        db.session.commit()
        
        return image, None
    
    @staticmethod
    def get_images(request_id):
        return RepairImage.query.filter_by(repair_request_id=request_id).all()
