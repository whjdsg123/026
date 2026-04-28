import os
from dotenv import load_dotenv

from app import create_app

dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

app = create_app(os.getenv('FLASK_ENV') or 'default')


@app.shell_context_processor
def make_shell_context():
    from app.extensions import db
    from app.models import (
        User, Owner, Property, PropertyProcess, PropertyFee, FeeFreeze,
        RepairRequest, Complaint, Facility, Reservation, Notification, Todo, MeterReading
    )
    return {
        'db': db,
        'User': User,
        'Owner': Owner,
        'Property': Property,
        'PropertyProcess': PropertyProcess,
        'PropertyFee': PropertyFee,
        'FeeFreeze': FeeFreeze,
        'RepairRequest': RepairRequest,
        'Complaint': Complaint,
        'Facility': Facility,
        'Reservation': Reservation,
        'Notification': Notification,
        'Todo': Todo,
        'MeterReading': MeterReading
    }


@app.cli.command()
def init_data():
    from init_db import init_sample_data
    init_sample_data()
    print('Sample data initialized successfully.')


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
