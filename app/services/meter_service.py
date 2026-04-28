from datetime import datetime, date
from calendar import monthrange

from app.extensions import db
from app.models import MeterReading, Property, Owner


class MeterReadingService:
    
    @staticmethod
    def create_reading(data):
        property_id = data.get('property_id')
        meter_type = data.get('meter_type')
        reading_value = data.get('reading_value')
        reading_date = data.get('reading_date')
        
        if isinstance(reading_date, str):
            reading_date = datetime.strptime(reading_date, '%Y-%m-%d').date()
        
        property_obj = Property.query.get(property_id)
        if not property_obj:
            return None, '房产不存在'
        
        if meter_type not in ['water', 'electricity', 'gas']:
            return None, '无效的抄表类型'
        
        latest_reading = MeterReading.query.filter_by(
            property_id=property_id,
            meter_type=meter_type
        ).order_by(MeterReading.reading_date.desc()).first()
        
        previous_reading = None
        consumption = None
        
        if latest_reading:
            if reading_date <= latest_reading.reading_date:
                return None, f'抄表日期不能早于最后一次抄表日期 {latest_reading.reading_date}'
            
            if reading_value < latest_reading.reading_value:
                return None, f'抄表数值不能小于上次读数 {latest_reading.reading_value}'
            
            previous_reading = latest_reading.reading_value
            consumption = reading_value - previous_reading
        
        reading = MeterReading(
            property_id=property_id,
            meter_type=meter_type,
            reading_value=reading_value,
            reading_date=reading_date,
            previous_reading=previous_reading,
            consumption=consumption,
            read_by=data.get('read_by'),
            remark=data.get('remark'),
            is_billed=False
        )
        
        db.session.add(reading)
        db.session.commit()
        
        return reading, None
    
    @staticmethod
    def get_readings(property_id=None, meter_type=None, read_by=None, 
                    start_date=None, end_date=None, is_billed=None, 
                    page=1, per_page=20):
        query = MeterReading.query
        
        if property_id:
            query = query.filter_by(property_id=property_id)
        if meter_type:
            query = query.filter_by(meter_type=meter_type)
        if read_by:
            query = query.filter_by(read_by=read_by)
        if is_billed is not None:
            query = query.filter_by(is_billed=is_billed)
        
        if start_date:
            if isinstance(start_date, str):
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            query = query.filter(MeterReading.reading_date >= start_date)
        
        if end_date:
            if isinstance(end_date, str):
                end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            query = query.filter(MeterReading.reading_date <= end_date)
        
        pagination = query.order_by(
            MeterReading.reading_date.desc(),
            MeterReading.meter_type
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return pagination
    
    @staticmethod
    def get_reading_by_id(reading_id):
        return MeterReading.query.get(reading_id)
    
    @staticmethod
    def update_reading(reading_id, data):
        reading = MeterReading.query.get(reading_id)
        if not reading:
            return None, '抄表记录不存在'
        
        if reading.is_billed:
            return None, '已结算的抄表记录不可修改'
        
        reading_value = data.get('reading_value')
        if reading_value is not None:
            latest_readings = MeterReading.query.filter_by(
                property_id=reading.property_id,
                meter_type=reading.meter_type
            ).order_by(MeterReading.reading_date.desc()).limit(2).all()
            
            if len(latest_readings) >= 2:
                prev_reading = latest_readings[1]
                if reading_value < prev_reading.reading_value:
                    return None, f'抄表数值不能小于上次读数 {prev_reading.reading_value}'
                
                reading.previous_reading = prev_reading.reading_value
                reading.consumption = reading_value - prev_reading.reading_value
            
            reading.reading_value = reading_value
        
        for key in ['remark', 'read_by']:
            if key in data:
                setattr(reading, key, data[key])
        
        db.session.commit()
        
        return reading, None
    
    @staticmethod
    def delete_reading(reading_id):
        reading = MeterReading.query.get(reading_id)
        if not reading:
            return None, '抄表记录不存在'
        
        if reading.is_billed:
            return None, '已结算的抄表记录不可删除'
        
        db.session.delete(reading)
        db.session.commit()
        
        return reading, None
    
    @staticmethod
    def get_monthly_statistics(property_id, year, month):
        _, last_day = monthrange(year, month)
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)
        
        readings = MeterReading.query.filter(
            MeterReading.property_id == property_id,
            MeterReading.reading_date >= start_date,
            MeterReading.reading_date <= end_date
        ).all()
        
        stats = {
            'property_id': property_id,
            'year': year,
            'month': month,
            'water': {'total': 0, 'count': 0},
            'electricity': {'total': 0, 'count': 0},
            'gas': {'total': 0, 'count': 0}
        }
        
        for reading in readings:
            meter_type = reading.meter_type
            if meter_type in stats:
                if reading.consumption:
                    stats[meter_type]['total'] += reading.consumption
                stats[meter_type]['count'] += 1
        
        return stats
    
    @staticmethod
    def get_property_latest_reading(property_id, meter_type=None):
        query = MeterReading.query.filter_by(property_id=property_id)
        
        if meter_type:
            query = query.filter_by(meter_type=meter_type)
        
        query = query.order_by(
            MeterReading.meter_type,
            MeterReading.reading_date.desc()
        )
        
        readings = query.all()
        
        latest = {}
        seen_types = set()
        
        for reading in readings:
            if reading.meter_type not in seen_types:
                latest[reading.meter_type] = reading.to_dict()
                seen_types.add(reading.meter_type)
        
        return latest
    
    @staticmethod
    def mark_as_billed(reading_ids):
        readings = MeterReading.query.filter(MeterReading.id.in_(reading_ids)).all()
        
        for reading in readings:
            reading.is_billed = True
        
        db.session.commit()
        
        return len(readings)
