from datetime import datetime, date, timedelta
from app import create_app
from app.extensions import db
from app.models import (
    User, Owner, Property, Facility,
    PropertyFee, FeeFreeze, RepairRequest,
    Complaint, Reservation
)


def init_sample_data():
    app = create_app()
    
    with app.app_context():
        db.create_all()
        
        if User.query.filter_by(username='admin').first():
            print('Sample data already exists. Skipping.')
            return
        
        admin = User(
            username='admin',
            email='admin@property.com',
            role='admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        
        manager = User(
            username='manager',
            email='manager@property.com',
            role='manager'
        )
        manager.set_password('manager123')
        db.session.add(manager)
        
        staff = User(
            username='staff',
            email='staff@property.com',
            role='staff'
        )
        staff.set_password('staff123')
        db.session.add(staff)
        
        maintenance = User(
            username='maintenance',
            email='maintenance@property.com',
            role='maintenance'
        )
        maintenance.set_password('maintenance123')
        db.session.add(maintenance)
        
        owner1_user = User(
            username='owner1',
            email='owner1@example.com',
            role='owner'
        )
        owner1_user.set_password('owner123')
        db.session.add(owner1_user)
        
        owner2_user = User(
            username='owner2',
            email='owner2@example.com',
            role='owner'
        )
        owner2_user.set_password('owner123')
        db.session.add(owner2_user)
        
        db.session.flush()
        
        owner1 = Owner(
            user_id=owner1_user.id,
            full_name='张三',
            phone='13800138001',
            id_card='110101199001011234',
            level='vip',
            balance=5000.0,
            access_allowed=True
        )
        db.session.add(owner1)
        
        owner2 = Owner(
            user_id=owner2_user.id,
            full_name='李四',
            phone='13800138002',
            id_card='110101199002022345',
            level='normal',
            balance=1000.0,
            access_allowed=True
        )
        db.session.add(owner2)
        
        db.session.flush()
        
        properties_data = [
            {'number': 'A-01-0101', 'building': 'A栋', 'unit': '1单元', 'floor': '1层', 'room': '01室', 'area': 120.5, 'owner_id': owner1.id},
            {'number': 'A-01-0201', 'building': 'A栋', 'unit': '1单元', 'floor': '2层', 'room': '01室', 'area': 95.0, 'owner_id': owner2.id},
            {'number': 'A-01-0301', 'building': 'A栋', 'unit': '1单元', 'floor': '3层', 'room': '01室', 'area': 140.0, 'owner_id': None},
            {'number': 'B-01-0101', 'building': 'B栋', 'unit': '1单元', 'floor': '1层', 'room': '01室', 'area': 100.0, 'owner_id': None},
        ]
        
        for prop_data in properties_data:
            prop = Property(
                property_number=prop_data['number'],
                building=prop_data['building'],
                unit=prop_data['unit'],
                floor=prop_data['floor'],
                room_number=prop_data['room'],
                area=prop_data['area'],
                property_type='住宅',
                owner_id=prop_data['owner_id'],
                status='已入住' if prop_data['owner_id'] else '空置',
                delivery_date=date(2024, 1, 15) if prop_data['owner_id'] else None
            )
            db.session.add(prop)
        
        clubhouse = Facility(
            facility_code='F001',
            name='小区会所',
            facility_type='clubhouse',
            description='小区多功能会所，可举办各类活动',
            capacity=50,
            fee_per_hour=100.0,
            min_level_required='normal',
            is_active=True,
            open_time='08:00',
            close_time='22:00'
        )
        db.session.add(clubhouse)
        
        gym = Facility(
            facility_code='F002',
            name='健身房',
            facility_type='gym',
            description='配备专业健身器材的健身房',
            capacity=30,
            fee_per_hour=50.0,
            min_level_required='normal',
            is_active=True,
            open_time='06:00',
            close_time='22:00'
        )
        db.session.add(gym)
        
        db.session.commit()
        
        print('Sample data created successfully!')
        print('\nCreated accounts:')
        print('  Admin: username=admin, password=admin123')
        print('  Manager: username=manager, password=manager123')
        print('  Staff: username=staff, password=staff123')
        print('  Maintenance: username=maintenance, password=maintenance123')
        print('  Owner 1 (VIP): username=owner1, password=owner123')
        print('  Owner 2 (Normal): username=owner2, password=owner123')


if __name__ == '__main__':
    init_sample_data()
