from datetime import datetime
from flask import current_app

from app.extensions import scheduler, db
from app.services import FeeService


def auto_freeze_monthly_fees():
    with scheduler.app.app_context():
        try:
            today = datetime.now()
            if today.day == 1:
                year = today.year
                month = today.month
                
                results = FeeService.batch_freeze_monthly_fees(year, month)
                
                success_count = sum(1 for r in results if r['success'])
                current_app.logger.info(
                    f'自动冻结物业费完成: {year}年{month}月, 成功{success_count}条, 共{len(results)}条'
                )
        except Exception as e:
            current_app.logger.error(f'自动冻结物业费失败: {str(e)}')


def send_due_reminders():
    with scheduler.app.app_context():
        try:
            count = FeeService.send_due_reminders(7)
            if count > 0:
                current_app.logger.info(f'发送催缴通知: {count}条')
        except Exception as e:
            current_app.logger.error(f'发送催缴通知失败: {str(e)}')


def check_expired_reservations():
    from app.models import Reservation
    from datetime import date, time
    
    with scheduler.app.app_context():
        try:
            today = date.today()
            now = datetime.now().time()
            
            expired_reservations = Reservation.query.filter(
                Reservation.reservation_date < today,
                Reservation.status.in_(['已确认', '已签到'])
            ).all()
            
            for reservation in expired_reservations:
                if reservation.status == '已签到':
                    from app.services import ReservationService
                    ReservationService.check_out(reservation.id)
                else:
                    reservation.status = '已过期'
            
            db.session.commit()
            if expired_reservations:
                current_app.logger.info(f'处理过期预约: {len(expired_reservations)}条')
        except Exception as e:
            current_app.logger.error(f'处理过期预约失败: {str(e)}')


def setup_scheduled_tasks(app):
    scheduler.app = app
    
    if not scheduler.get_job('auto_freeze_fees'):
        scheduler.add_job(
            id='auto_freeze_fees',
            func=auto_freeze_monthly_fees,
            trigger='cron',
            day=1,
            hour=1,
            minute=0
        )
    
    if not scheduler.get_job('send_due_reminders'):
        scheduler.add_job(
            id='send_due_reminders',
            func=send_due_reminders,
            trigger='cron',
            hour=9,
            minute=0
        )
    
    if not scheduler.get_job('check_expired_reservations'):
        scheduler.add_job(
            id='check_expired_reservations',
            func=check_expired_reservations,
            trigger='cron',
            hour=0,
            minute=30
        )
    
    app.logger.info('定时任务已配置')
