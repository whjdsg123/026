from datetime import datetime
import re
from difflib import SequenceMatcher

from app.extensions import db
from app.models import Complaint, User


class ComplaintService:
    
    @staticmethod
    def generate_complaint_number():
        today = datetime.now()
        date_prefix = today.strftime('%Y%m%d')
        
        latest = Complaint.query.filter(
            Complaint.complaint_number.like(f'CP{date_prefix}%')
        ).order_by(Complaint.complaint_number.desc()).first()
        
        if latest:
            seq = int(latest.complaint_number[-4:]) + 1
        else:
            seq = 1
        
        return f'CP{date_prefix}{seq:04d}'
    
    @staticmethod
    def check_duplicate(title, content, submitter_id, threshold=0.7, days_range=1):
        from datetime import timedelta
        
        start_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        if days_range > 0:
            start_time = start_time - timedelta(days=days_range - 1)
        
        recent_complaints = Complaint.query.filter(
            Complaint.submitter_id == submitter_id,
            Complaint.status.notin_(['已关闭', '已合并']),
            Complaint.submit_time >= start_time
        ).all()
        
        for complaint in recent_complaints:
            title_similarity = SequenceMatcher(None, title, complaint.title).ratio()
            
            content_similarity = SequenceMatcher(None, content, complaint.content or '').ratio()
            
            if title_similarity >= threshold or content_similarity >= threshold:
                return True, complaint.id, {
                    'title_similarity': title_similarity,
                    'content_similarity': content_similarity,
                    'existing_complaint': {
                        'id': complaint.id,
                        'complaint_number': complaint.complaint_number,
                        'title': complaint.title,
                        'status': complaint.status,
                        'submit_time': complaint.submit_time.isoformat() if complaint.submit_time else None
                    }
                }
        
        return False, None, None
    
    @staticmethod
    def create_complaint(submitter_id, data):
        title = data.get('title', '')
        content = data.get('content', '')
        threshold = data.get('duplicate_threshold', 0.7)
        days_range = data.get('duplicate_days_range', 1)
        
        is_duplicate, duplicate_of_id, duplicate_info = ComplaintService.check_duplicate(
            title, content, submitter_id, threshold, days_range
        )
        
        status = '待审核'
        if is_duplicate:
            if data.get('ignore_duplicate', False):
                status = '待审核'
                is_duplicate = False
                duplicate_of_id = None
            else:
                status = '疑似重复'
        
        complaint = Complaint(
            complaint_number=ComplaintService.generate_complaint_number(),
            submitter_id=submitter_id,
            complaint_type=data.get('complaint_type'),
            title=title,
            content=content,
            is_duplicate=is_duplicate,
            duplicate_of_id=duplicate_of_id,
            status=status
        )
        
        db.session.add(complaint)
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        from app.services.todo_service import TodoService
        
        NotificationService.create_notification(
            user_id=submitter_id,
            notification_type='投诉提交',
            title='投诉/建议已提交',
            content=f'您的投诉/建议"[{complaint.complaint_type}] {complaint.title}"已成功提交，编号：{complaint.complaint_number}。',
            related_type='complaint',
            related_id=complaint.id
        )
        
        TodoService.create_todo_for_staff(
            title=f'新投诉待审核：{complaint.title}',
            description=f'投诉编号：{complaint.complaint_number}，类型：{complaint.complaint_type}，{"疑似重复，请注意查重" if is_duplicate else "请及时审核处理"}。',
            priority='high',
            related_type='complaint',
            related_id=complaint.id
        )
        
        result = complaint.to_dict()
        if duplicate_info:
            result['duplicate_info'] = duplicate_info
        
        return result, None
    
    @staticmethod
    def get_complaints(submitter_id=None, status=None, complaint_type=None, page=1, per_page=20):
        query = Complaint.query
        
        if submitter_id:
            query = query.filter_by(submitter_id=submitter_id)
        if status:
            query = query.filter_by(status=status)
        if complaint_type:
            query = query.filter_by(complaint_type=complaint_type)
        
        pagination = query.order_by(
            Complaint.submit_time.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def get_complaint_by_id(complaint_id):
        return Complaint.query.get(complaint_id)
    
    @staticmethod
    def review_complaint(complaint_id, reviewer_id, approve=True, remark=None):
        complaint = Complaint.query.get(complaint_id)
        if not complaint:
            return None, '投诉记录不存在'
        
        if complaint.status not in ['待审核', '疑似重复']:
            return None, '该投诉状态不允许审核'
        
        complaint.reviewer_id = reviewer_id
        complaint.review_time = datetime.utcnow()
        complaint.review_remark = remark
        
        if approve:
            if complaint.is_duplicate:
                complaint.status = '已合并'
            else:
                complaint.status = '已认领'
                complaint.handle_start_time = datetime.utcnow()
        else:
            complaint.status = '已驳回'
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        
        NotificationService.create_notification(
            user_id=complaint.submitter_id,
            notification_type='投诉审核',
            title=f'投诉/建议已{"通过审核" if approve else "被驳回"}',
            content=f'您的投诉/建议"[{complaint.complaint_type}] {complaint.title}"已{"通过审核，正在处理中" if approve else f"被驳回，原因：{remark or '未说明'}"}。',
            related_type='complaint',
            related_id=complaint.id
        )
        
        return complaint, None
    
    @staticmethod
    def assign_handler(complaint_id, handler_id):
        complaint = Complaint.query.get(complaint_id)
        if not complaint:
            return None, '投诉记录不存在'
        
        if complaint.status != '已认领':
            return None, '该投诉状态不允许分配处理人'
        
        handler = User.query.get(handler_id)
        if not handler:
            return None, '处理人不存在'
        
        complaint.handler_id = handler_id
        complaint.handle_start_time = datetime.utcnow()
        complaint.status = '处理中'
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        from app.services.todo_service import TodoService
        
        NotificationService.create_notification(
            user_id=handler_id,
            notification_type='投诉指派',
            title='您有新的投诉处理任务',
            content=f'新指派投诉：{complaint.title}，编号：{complaint.complaint_number}，请及时处理。',
            related_type='complaint',
            related_id=complaint.id
        )
        
        TodoService.create_todo(
            user_id=handler_id,
            title=f'投诉处理任务：{complaint.title}',
            description=f'投诉编号：{complaint.complaint_number}，类型：{complaint.complaint_type}，请及时处理并反馈结果。',
            priority='high',
            related_type='complaint',
            related_id=complaint.id
        )
        
        return complaint, None
    
    @staticmethod
    def complete_complaint(complaint_id, handle_result):
        complaint = Complaint.query.get(complaint_id)
        if not complaint:
            return None, '投诉记录不存在'
        
        if complaint.status != '处理中':
            return None, '该投诉状态不允许完成'
        
        complaint.handle_complete_time = datetime.utcnow()
        complaint.handle_result = handle_result
        complaint.status = '待确认'
        
        db.session.commit()
        
        from app.services.notification_service import NotificationService
        
        NotificationService.create_notification(
            user_id=complaint.submitter_id,
            notification_type='投诉处理',
            title='投诉/建议已处理，请确认',
            content=f'您的投诉/建议"[{complaint.complaint_type}] {complaint.title}"已处理。处理结果：{handle_result}。请确认处理结果。',
            related_type='complaint',
            related_id=complaint.id
        )
        
        return complaint, None
    
    @staticmethod
    def confirm_complaint(complaint_id, satisfaction_score=None):
        complaint = Complaint.query.get(complaint_id)
        if not complaint:
            return None, '投诉记录不存在'
        
        if complaint.status != '待确认':
            return None, '该投诉状态不允许确认'
        
        complaint.submitter_confirmation = True
        complaint.satisfaction_score = satisfaction_score
        complaint.status = '已关闭'
        
        db.session.commit()
        
        return complaint, None
    
    @staticmethod
    def merge_complaints(target_id, source_ids):
        target = Complaint.query.get(target_id)
        if not target:
            return None, '目标投诉不存在'
        
        for source_id in source_ids:
            if source_id == target_id:
                continue
            
            source = Complaint.query.get(source_id)
            if source:
                source.duplicate_of_id = target_id
                source.is_duplicate = True
                source.status = '已合并'
        
        db.session.commit()
        
        return target, None
