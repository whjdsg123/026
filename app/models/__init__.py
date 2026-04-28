from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin

from app.extensions import db


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='owner')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    owner_profile = db.relationship('Owner', back_populates='user', uselist=False, cascade='all, delete-orphan')
    repair_requests = db.relationship('RepairRequest', back_populates='owner', lazy='dynamic')
    complaints = db.relationship('Complaint', back_populates='submitter', lazy='dynamic')
    assigned_repairs = db.relationship('RepairRequest', back_populates='assigned_to', lazy='dynamic', 
                                         foreign_keys='RepairRequest.assigned_to_id')
    reviewed_complaints = db.relationship('Complaint', back_populates='reviewer', lazy='dynamic',
                                           foreign_keys='Complaint.reviewer_id')
    notifications = db.relationship('Notification', back_populates='user', lazy='dynamic')
    todos = db.relationship('Todo', back_populates='user', lazy='dynamic')
    reservations = db.relationship('Reservation', back_populates='owner', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Owner(db.Model):
    __tablename__ = 'owners'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    id_card = db.Column(db.String(20))
    address = db.Column(db.String(200))
    level = db.Column(db.String(20), default='normal')
    balance = db.Column(db.Float, default=0.0)
    access_allowed = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', back_populates='owner_profile')
    properties = db.relationship('Property', back_populates='owner', lazy='dynamic')
    fee_records = db.relationship('PropertyFee', back_populates='owner', lazy='dynamic')
    fee_freezes = db.relationship('FeeFreeze', back_populates='owner', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'full_name': self.full_name,
            'phone': self.phone,
            'id_card': self.id_card,
            'address': self.address,
            'level': self.level,
            'balance': self.balance,
            'access_allowed': self.access_allowed,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Property(db.Model):
    __tablename__ = 'properties'
    
    id = db.Column(db.Integer, primary_key=True)
    property_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    building = db.Column(db.String(50))
    unit = db.Column(db.String(20))
    floor = db.Column(db.String(20))
    room_number = db.Column(db.String(20))
    area = db.Column(db.Float, nullable=False)
    property_type = db.Column(db.String(50), default='住宅')
    owner_id = db.Column(db.Integer, db.ForeignKey('owners.id'), index=True)
    status = db.Column(db.String(50), default='空置')
    delivery_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    owner = db.relationship('Owner', back_populates='properties')
    processes = db.relationship('PropertyProcess', back_populates='property', lazy='dynamic')
    fee_records = db.relationship('PropertyFee', back_populates='property', lazy='dynamic')
    repair_requests = db.relationship('RepairRequest', back_populates='property', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'property_number': self.property_number,
            'building': self.building,
            'unit': self.unit,
            'floor': self.floor,
            'room_number': self.room_number,
            'area': self.area,
            'property_type': self.property_type,
            'owner_id': self.owner_id,
            'status': self.status,
            'delivery_date': self.delivery_date.isoformat() if self.delivery_date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class PropertyProcess(db.Model):
    __tablename__ = 'property_processes'
    
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    process_type = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(50), default='待处理')
    description = db.Column(db.Text)
    submit_date = db.Column(db.DateTime, default=datetime.utcnow)
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    approval_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_date = db.Column(db.DateTime)
    approval_remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    property = db.relationship('Property', back_populates='processes')
    
    def to_dict(self):
        return {
            'id': self.id,
            'property_id': self.property_id,
            'process_type': self.process_type,
            'status': self.status,
            'description': self.description,
            'submit_date': self.submit_date.isoformat() if self.submit_date else None,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'approval_by': self.approval_by,
            'approval_date': self.approval_date.isoformat() if self.approval_date else None,
            'approval_remark': self.approval_remark,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class PropertyFee(db.Model):
    __tablename__ = 'property_fees'
    
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('owners.id'), nullable=False, index=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    fee_year = db.Column(db.Integer, nullable=False)
    fee_month = db.Column(db.Integer, nullable=False)
    base_amount = db.Column(db.Float, nullable=False)
    additional_fee = db.Column(db.Float, default=0.0)
    discount_amount = db.Column(db.Float, default=0.0)
    total_amount = db.Column(db.Float, nullable=False)
    paid_amount = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default='待缴费')
    due_date = db.Column(db.Date)
    payment_date = db.Column(db.DateTime)
    payment_method = db.Column(db.String(50))
    transaction_id = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    owner = db.relationship('Owner', back_populates='fee_records')
    property = db.relationship('Property', back_populates='fee_records')
    
    @property
    def outstanding_amount(self):
        return self.total_amount - self.paid_amount
    
    def to_dict(self):
        return {
            'id': self.id,
            'owner_id': self.owner_id,
            'property_id': self.property_id,
            'fee_year': self.fee_year,
            'fee_month': self.fee_month,
            'base_amount': self.base_amount,
            'additional_fee': self.additional_fee,
            'discount_amount': self.discount_amount,
            'total_amount': self.total_amount,
            'paid_amount': self.paid_amount,
            'outstanding_amount': self.outstanding_amount,
            'status': self.status,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'payment_date': self.payment_date.isoformat() if self.payment_date else None,
            'payment_method': self.payment_method,
            'transaction_id': self.transaction_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class FeeFreeze(db.Model):
    __tablename__ = 'fee_freezes'
    
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('owners.id'), nullable=False, index=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    freeze_year = db.Column(db.Integer, nullable=False)
    freeze_month = db.Column(db.Integer, nullable=False)
    frozen_amount = db.Column(db.Float, nullable=False)
    freeze_type = db.Column(db.String(20), default='manual')
    is_active = db.Column(db.Boolean, default=True)
    freeze_date = db.Column(db.DateTime, default=datetime.utcnow)
    release_date = db.Column(db.DateTime)
    triggered_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    owner = db.relationship('Owner', back_populates='fee_freezes')
    
    def to_dict(self):
        return {
            'id': self.id,
            'owner_id': self.owner_id,
            'property_id': self.property_id,
            'freeze_year': self.freeze_year,
            'freeze_month': self.freeze_month,
            'frozen_amount': self.frozen_amount,
            'freeze_type': self.freeze_type,
            'is_active': self.is_active,
            'freeze_date': self.freeze_date.isoformat() if self.freeze_date else None,
            'release_date': self.release_date.isoformat() if self.release_date else None,
            'triggered_by': self.triggered_by,
            'remark': self.remark,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class RepairRequest(db.Model):
    __tablename__ = 'repair_requests'
    
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    repair_type = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='待受理')
    priority = db.Column(db.String(20), default='普通')
    submit_time = db.Column(db.DateTime, default=datetime.utcnow)
    accept_time = db.Column(db.DateTime)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    assign_time = db.Column(db.DateTime)
    start_time = db.Column(db.DateTime)
    complete_time = db.Column(db.DateTime)
    actual_cost = db.Column(db.Float)
    owner_confirmation = db.Column(db.Boolean, default=False)
    confirmation_time = db.Column(db.DateTime)
    satisfaction_score = db.Column(db.Integer)
    remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    owner = db.relationship('User', back_populates='repair_requests', foreign_keys=[owner_id])
    assigned_to = db.relationship('User', back_populates='assigned_repairs', foreign_keys=[assigned_to_id])
    property = db.relationship('Property', back_populates='repair_requests')
    images = db.relationship('RepairImage', back_populates='repair_request', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'owner_id': self.owner_id,
            'property_id': self.property_id,
            'repair_type': self.repair_type,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'priority': self.priority,
            'submit_time': self.submit_time.isoformat() if self.submit_time else None,
            'accept_time': self.accept_time.isoformat() if self.accept_time else None,
            'assigned_to_id': self.assigned_to_id,
            'assign_time': self.assign_time.isoformat() if self.assign_time else None,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'complete_time': self.complete_time.isoformat() if self.complete_time else None,
            'actual_cost': self.actual_cost,
            'owner_confirmation': self.owner_confirmation,
            'confirmation_time': self.confirmation_time.isoformat() if self.confirmation_time else None,
            'satisfaction_score': self.satisfaction_score,
            'remark': self.remark,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class RepairImage(db.Model):
    __tablename__ = 'repair_images'
    
    id = db.Column(db.Integer, primary_key=True)
    repair_request_id = db.Column(db.Integer, db.ForeignKey('repair_requests.id'), nullable=False, index=True)
    image_url = db.Column(db.String(500), nullable=False)
    image_type = db.Column(db.String(20), default='before')
    upload_time = db.Column(db.DateTime, default=datetime.utcnow)
    
    repair_request = db.relationship('RepairRequest', back_populates='images')
    
    def to_dict(self):
        return {
            'id': self.id,
            'repair_request_id': self.repair_request_id,
            'image_url': self.image_url,
            'image_type': self.image_type,
            'upload_time': self.upload_time.isoformat() if self.upload_time else None
        }


class Complaint(db.Model):
    __tablename__ = 'complaints'
    
    id = db.Column(db.Integer, primary_key=True)
    complaint_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    submitter_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    complaint_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), default='待审核')
    is_duplicate = db.Column(db.Boolean, default=False)
    duplicate_of_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), index=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    review_time = db.Column(db.DateTime)
    review_remark = db.Column(db.Text)
    handler_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    handle_start_time = db.Column(db.DateTime)
    handle_complete_time = db.Column(db.DateTime)
    handle_result = db.Column(db.Text)
    submitter_confirmation = db.Column(db.Boolean, default=False)
    satisfaction_score = db.Column(db.Integer)
    submit_time = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    submitter = db.relationship('User', back_populates='complaints', foreign_keys=[submitter_id])
    reviewer = db.relationship('User', back_populates='reviewed_complaints', foreign_keys=[reviewer_id])
    duplicates = db.relationship('Complaint', backref='original_complaint', remote_side=[id], lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'complaint_number': self.complaint_number,
            'submitter_id': self.submitter_id,
            'complaint_type': self.complaint_type,
            'title': self.title,
            'content': self.content,
            'status': self.status,
            'is_duplicate': self.is_duplicate,
            'duplicate_of_id': self.duplicate_of_id,
            'reviewer_id': self.reviewer_id,
            'review_time': self.review_time.isoformat() if self.review_time else None,
            'review_remark': self.review_remark,
            'handler_id': self.handler_id,
            'handle_start_time': self.handle_start_time.isoformat() if self.handle_start_time else None,
            'handle_complete_time': self.handle_complete_time.isoformat() if self.handle_complete_time else None,
            'handle_result': self.handle_result,
            'submitter_confirmation': self.submitter_confirmation,
            'satisfaction_score': self.satisfaction_score,
            'submit_time': self.submit_time.isoformat() if self.submit_time else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Facility(db.Model):
    __tablename__ = 'facilities'
    
    id = db.Column(db.Integer, primary_key=True)
    facility_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    facility_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    capacity = db.Column(db.Integer, default=1)
    fee_per_hour = db.Column(db.Float, default=0.0)
    min_level_required = db.Column(db.String(20), default='normal')
    is_active = db.Column(db.Boolean, default=True)
    open_time = db.Column(db.String(20), default='08:00')
    close_time = db.Column(db.String(20), default='22:00')
    qr_code = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    reservations = db.relationship('Reservation', back_populates='facility', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'facility_code': self.facility_code,
            'name': self.name,
            'facility_type': self.facility_type,
            'description': self.description,
            'capacity': self.capacity,
            'fee_per_hour': self.fee_per_hour,
            'min_level_required': self.min_level_required,
            'is_active': self.is_active,
            'open_time': self.open_time,
            'close_time': self.close_time,
            'qr_code': self.qr_code,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Reservation(db.Model):
    __tablename__ = 'reservations'
    
    id = db.Column(db.Integer, primary_key=True)
    reservation_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    facility_id = db.Column(db.Integer, db.ForeignKey('facilities.id'), nullable=False, index=True)
    reservation_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    people_count = db.Column(db.Integer, default=1)
    status = db.Column(db.String(50), default='待确认')
    total_fee = db.Column(db.Float, default=0.0)
    qr_code = db.Column(db.String(500))
    check_in_time = db.Column(db.DateTime)
    check_out_time = db.Column(db.DateTime)
    actual_duration = db.Column(db.Integer)
    submit_time = db.Column(db.DateTime, default=datetime.utcnow)
    cancel_time = db.Column(db.DateTime)
    cancel_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    owner = db.relationship('User', back_populates='reservations')
    facility = db.relationship('Facility', back_populates='reservations')
    usage_records = db.relationship('FacilityUsage', back_populates='reservation', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'reservation_number': self.reservation_number,
            'owner_id': self.owner_id,
            'facility_id': self.facility_id,
            'reservation_date': self.reservation_date.isoformat() if self.reservation_date else None,
            'start_time': str(self.start_time) if self.start_time else None,
            'end_time': str(self.end_time) if self.end_time else None,
            'people_count': self.people_count,
            'status': self.status,
            'total_fee': self.total_fee,
            'qr_code': self.qr_code,
            'check_in_time': self.check_in_time.isoformat() if self.check_in_time else None,
            'check_out_time': self.check_out_time.isoformat() if self.check_out_time else None,
            'actual_duration': self.actual_duration,
            'submit_time': self.submit_time.isoformat() if self.submit_time else None,
            'cancel_time': self.cancel_time.isoformat() if self.cancel_time else None,
            'cancel_reason': self.cancel_reason,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class FacilityUsage(db.Model):
    __tablename__ = 'facility_usages'
    
    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey('reservations.id'), nullable=False, index=True)
    check_in_time = db.Column(db.DateTime, nullable=False)
    check_out_time = db.Column(db.DateTime)
    duration_minutes = db.Column(db.Integer)
    check_in_method = db.Column(db.String(50), default='qr_code')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    reservation = db.relationship('Reservation', back_populates='usage_records')
    
    def to_dict(self):
        return {
            'id': self.id,
            'reservation_id': self.reservation_id,
            'check_in_time': self.check_in_time.isoformat() if self.check_in_time else None,
            'check_out_time': self.check_out_time.isoformat() if self.check_out_time else None,
            'duration_minutes': self.duration_minutes,
            'check_in_method': self.check_in_method,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    notification_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    is_read = db.Column(db.Boolean, default=False)
    read_time = db.Column(db.DateTime)
    is_sent = db.Column(db.Boolean, default=False)
    send_method = db.Column(db.String(50), default='system')
    related_type = db.Column(db.String(50))
    related_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', back_populates='notifications')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'notification_type': self.notification_type,
            'title': self.title,
            'content': self.content,
            'is_read': self.is_read,
            'read_time': self.read_time.isoformat() if self.read_time else None,
            'is_sent': self.is_sent,
            'send_method': self.send_method,
            'related_type': self.related_type,
            'related_id': self.related_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Todo(db.Model):
    __tablename__ = 'todos'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(20), default='normal')
    status = db.Column(db.String(20), default='pending')
    due_date = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    related_type = db.Column(db.String(50))
    related_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', back_populates='todos')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'description': self.description,
            'priority': self.priority,
            'status': self.status,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'related_type': self.related_type,
            'related_id': self.related_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class MeterReading(db.Model):
    __tablename__ = 'meter_readings'
    
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey('properties.id'), nullable=False, index=True)
    meter_type = db.Column(db.String(20), nullable=False)
    reading_value = db.Column(db.Float, nullable=False)
    reading_date = db.Column(db.Date, nullable=False)
    previous_reading = db.Column(db.Float)
    consumption = db.Column(db.Float)
    read_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    remark = db.Column(db.Text)
    is_billed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'property_id': self.property_id,
            'meter_type': self.meter_type,
            'reading_value': self.reading_value,
            'reading_date': self.reading_date.isoformat() if self.reading_date else None,
            'previous_reading': self.previous_reading,
            'consumption': self.consumption,
            'read_by': self.read_by,
            'remark': self.remark,
            'is_billed': self.is_billed,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
