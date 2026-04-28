from datetime import datetime

from app.extensions import db
from app.models import Todo, User


class TodoService:
    
    @staticmethod
    def create_todo(user_id, title, description=None, priority='normal', 
                    due_date=None, related_type=None, related_id=None):
        todo = Todo(
            user_id=user_id,
            title=title,
            description=description,
            priority=priority,
            status='pending',
            due_date=due_date,
            related_type=related_type,
            related_id=related_id
        )
        
        db.session.add(todo)
        db.session.commit()
        
        return todo
    
    @staticmethod
    def create_todo_for_staff(title, description=None, priority='normal', 
                               related_type=None, related_id=None):
        staff_users = User.query.filter(
            User.role.in_(['manager', 'staff', 'maintenance'])
        ).all()
        
        todos = []
        for staff in staff_users:
            todo = Todo(
                user_id=staff.id,
                title=title,
                description=description,
                priority=priority,
                status='pending',
                related_type=related_type,
                related_id=related_id
            )
            db.session.add(todo)
            todos.append(todo)
        
        db.session.commit()
        
        return todos
    
    @staticmethod
    def get_todos(user_id, status=None, priority=None, page=1, per_page=20):
        query = Todo.query.filter_by(user_id=user_id)
        
        if status:
            query = query.filter_by(status=status)
        if priority:
            query = query.filter_by(priority=priority)
        
        pagination = query.order_by(
            Todo.priority.desc(),
            Todo.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def update_todo(todo_id, data):
        todo = Todo.query.get(todo_id)
        if not todo:
            return None, '待办不存在'
        
        for key, value in data.items():
            if hasattr(todo, key) and key not in ['id', 'user_id', 'created_at']:
                setattr(todo, key, value)
        
        if data.get('status') == 'completed':
            todo.completed_at = datetime.utcnow()
        
        db.session.commit()
        
        return todo, None
    
    @staticmethod
    def complete_todo(todo_id):
        todo = Todo.query.get(todo_id)
        if not todo:
            return None, '待办不存在'
        
        todo.status = 'completed'
        todo.completed_at = datetime.utcnow()
        db.session.commit()
        
        return todo, None
    
    @staticmethod
    def delete_todo(todo_id):
        todo = Todo.query.get(todo_id)
        if not todo:
            return None, '待办不存在'
        
        db.session.delete(todo)
        db.session.commit()
        
        return todo, None
    
    @staticmethod
    def get_pending_count(user_id):
        return Todo.query.filter_by(
            user_id=user_id,
            status='pending'
        ).count()
