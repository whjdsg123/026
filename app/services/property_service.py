from datetime import datetime, date
from flask import current_app

from app.extensions import db
from app.models import Property, PropertyProcess, Owner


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
            return None, '流程状态不允许完成'
        
        process.status = '已完成'
        process.end_date = datetime.utcnow()
        
        property_obj = process.property
        if process.process_type == '交付':
            property_obj.status = '已入住'
            property_obj.delivery_date = date.today()
        elif process.process_type == '装修':
            property_obj.status = '已入住'
        elif process.process_type == '退租':
            property_obj.status = '已空置'
            property_obj.owner_id = None
        
        db.session.commit()
        return process, None
    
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
