from datetime import datetime
from flask import current_app
from flask_mail import Message

from app.extensions import db, mail
from app.models import Notification, User


class NotificationService:
    
    @staticmethod
    def create_notification(user_id, notification_type, title, content, 
                             related_type=None, related_id=None, send_method='system'):
        notification = Notification(
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            content=content,
            related_type=related_type,
            related_id=related_id,
            send_method=send_method
        )
        
        db.session.add(notification)
        
        if send_method == 'email':
            user = User.query.get(user_id)
            if user and user.email:
                try:
                    msg = Message(
                        subject=title,
                        recipients=[user.email],
                        body=content
                    )
                    mail.send(msg)
                    notification.is_sent = True
                except Exception as e:
                    current_app.logger.error(f'发送邮件失败: {str(e)}')
                    notification.is_sent = False
        
        db.session.commit()
        
        return notification
    
    @staticmethod
    def get_notifications(user_id, is_read=None, notification_type=None, page=1, per_page=20):
        query = Notification.query.filter_by(user_id=user_id)
        
        if is_read is not None:
            query = query.filter_by(is_read=is_read)
        if notification_type:
            query = query.filter_by(notification_type=notification_type)
        
        pagination = query.order_by(
            Notification.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def mark_as_read(notification_id):
        notification = Notification.query.get(notification_id)
        if not notification:
            return None, '通知不存在'
        
        notification.is_read = True
        notification.read_time = datetime.utcnow()
        db.session.commit()
        
        return notification, None
    
    @staticmethod
    def mark_all_as_read(user_id):
        notifications = Notification.query.filter_by(
            user_id=user_id,
            is_read=False
        ).all()
        
        for notification in notifications:
            notification.is_read = True
            notification.read_time = datetime.utcnow()
        
        db.session.commit()
        
        return len(notifications)
    
    @staticmethod
    def get_unread_count(user_id):
        return Notification.query.filter_by(
            user_id=user_id,
            is_read=False
        ).count()
    
    @staticmethod
    def batch_send_notifications(user_ids, notification_type, title, content, related_type=None, related_id=None):
        results = []
        for user_id in user_ids:
            try:
                notification = NotificationService.create_notification(
                    user_id=user_id,
                    notification_type=notification_type,
                    title=title,
                    content=content,
                    related_type=related_type,
                    related_id=related_id
                )
                results.append({'user_id': user_id, 'success': True, 'notification_id': notification.id})
            except Exception as e:
                results.append({'user_id': user_id, 'success': False, 'error': str(e)})
        
        return results
    
    @staticmethod
    def send_to_staff(notification_type, title, content, related_type=None, related_id=None):
        staff_users = User.query.filter(
            User.role.in_(['admin', 'manager', 'staff'])
        ).all()
        
        user_ids = [staff.id for staff in staff_users]
        return NotificationService.batch_send_notifications(
            user_ids, notification_type, title, content, related_type, related_id
        )
