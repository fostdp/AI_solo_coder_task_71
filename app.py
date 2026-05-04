from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from sqlalchemy import func

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pharmacy.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(100))
    phone = db.Column(db.String(50))
    address = db.Column(db.String(200))
    remark = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'contact': self.contact,
            'phone': self.phone,
            'address': self.address,
            'remark': self.remark,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }

class Medicine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    stock = db.Column(db.Integer, default=0)
    min_stock = db.Column(db.Integer, default=10)
    unit = db.Column(db.String(20), default='盒')
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'))
    cost_price = db.Column(db.Float, default=0)
    sell_price = db.Column(db.Float, default=0)
    expiry_date = db.Column(db.Date)
    batch_number = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = db.relationship('Supplier', backref='medicines')

    @property
    def gross_profit(self):
        if self.cost_price and self.sell_price:
            return self.sell_price - self.cost_price
        return 0

    @property
    def gross_profit_margin(self):
        if self.sell_price and self.sell_price > 0:
            return (self.gross_profit / self.sell_price) * 100
        return 0

    @property
    def expiry_status(self):
        if not self.expiry_date:
            return 'none'
        today = datetime.now().date()
        three_months_later = today + timedelta(days=90)
        if self.expiry_date < today:
            return 'expired'
        elif self.expiry_date <= three_months_later:
            return 'expiring_soon'
        else:
            return 'normal'

    @property
    def days_to_expiry(self):
        if not self.expiry_date:
            return None
        today = datetime.now().date()
        delta = self.expiry_date - today
        return delta.days

    def to_dict(self):
        supplier_dict = None
        if self.supplier:
            supplier_dict = {
                'id': self.supplier.id,
                'name': self.supplier.name,
                'phone': self.supplier.phone,
                'contact': self.supplier.contact
            }
        
        return {
            'id': self.id,
            'name': self.name,
            'stock': self.stock,
            'min_stock': self.min_stock,
            'unit': self.unit,
            'supplier_id': self.supplier_id,
            'supplier': supplier_dict,
            'cost_price': self.cost_price,
            'sell_price': self.sell_price,
            'gross_profit': round(self.gross_profit, 2),
            'gross_profit_margin': round(self.gross_profit_margin, 1),
            'expiry_date': self.expiry_date.strftime('%Y-%m-%d') if self.expiry_date else None,
            'expiry_status': self.expiry_status,
            'days_to_expiry': self.days_to_expiry,
            'batch_number': self.batch_number,
            'is_low_stock': self.stock <= self.min_stock,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/suppliers', methods=['GET'])
def get_suppliers():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return jsonify([s.to_dict() for s in suppliers])

@app.route('/api/suppliers/<int:id>', methods=['GET'])
def get_supplier(id):
    supplier = Supplier.query.get_or_404(id)
    return jsonify(supplier.to_dict())

@app.route('/api/suppliers', methods=['POST'])
def add_supplier():
    data = request.json
    supplier = Supplier(
        name=data['name'],
        contact=data.get('contact', ''),
        phone=data.get('phone', ''),
        address=data.get('address', ''),
        remark=data.get('remark', '')
    )
    db.session.add(supplier)
    db.session.commit()
    return jsonify(supplier.to_dict()), 201

@app.route('/api/suppliers/<int:id>', methods=['PUT'])
def update_supplier(id):
    supplier = Supplier.query.get_or_404(id)
    data = request.json
    
    if 'name' in data:
        supplier.name = data['name']
    if 'contact' in data:
        supplier.contact = data['contact']
    if 'phone' in data:
        supplier.phone = data['phone']
    if 'address' in data:
        supplier.address = data['address']
    if 'remark' in data:
        supplier.remark = data['remark']
    
    db.session.commit()
    return jsonify(supplier.to_dict())

@app.route('/api/suppliers/<int:id>', methods=['DELETE'])
def delete_supplier(id):
    supplier = Supplier.query.get_or_404(id)
    medicines = Medicine.query.filter_by(supplier_id=id).all()
    for medicine in medicines:
        medicine.supplier_id = None
    db.session.delete(supplier)
    db.session.commit()
    return jsonify({'message': '删除成功'}), 200

@app.route('/api/medicines', methods=['GET'])
def get_medicines():
    medicines = Medicine.query.order_by(Medicine.updated_at.desc()).all()
    return jsonify([med.to_dict() for med in medicines])

@app.route('/api/medicines/<int:id>', methods=['GET'])
def get_medicine(id):
    medicine = Medicine.query.get_or_404(id)
    return jsonify(medicine.to_dict())

@app.route('/api/medicines', methods=['POST'])
def add_medicine():
    data = request.json
    expiry_date = None
    if data.get('expiry_date'):
        try:
            expiry_date = datetime.strptime(data['expiry_date'], '%Y-%m-%d').date()
        except (ValueError, TypeError):
            pass
    
    medicine = Medicine(
        name=data['name'],
        stock=data.get('stock', 0),
        min_stock=data.get('min_stock', 10),
        unit=data.get('unit', '盒'),
        supplier_id=data.get('supplier_id'),
        cost_price=data.get('cost_price', 0),
        sell_price=data.get('sell_price', 0),
        expiry_date=expiry_date,
        batch_number=data.get('batch_number', '')
    )
    db.session.add(medicine)
    db.session.commit()
    return jsonify(medicine.to_dict()), 201

@app.route('/api/medicines/<int:id>', methods=['PUT'])
def update_medicine(id):
    medicine = Medicine.query.get_or_404(id)
    data = request.json
    
    if 'name' in data:
        medicine.name = data['name']
    if 'stock' in data:
        medicine.stock = data['stock']
    if 'min_stock' in data:
        medicine.min_stock = data['min_stock']
    if 'unit' in data:
        medicine.unit = data['unit']
    if 'supplier_id' in data:
        medicine.supplier_id = data['supplier_id'] if data['supplier_id'] else None
    if 'cost_price' in data:
        medicine.cost_price = data['cost_price']
    if 'sell_price' in data:
        medicine.sell_price = data['sell_price']
    if 'expiry_date' in data:
        if data['expiry_date']:
            try:
                medicine.expiry_date = datetime.strptime(data['expiry_date'], '%Y-%m-%d').date()
            except (ValueError, TypeError):
                pass
        else:
            medicine.expiry_date = None
    if 'batch_number' in data:
        medicine.batch_number = data['batch_number']
    
    db.session.commit()
    return jsonify(medicine.to_dict())

@app.route('/api/medicines/<int:id>/reduce', methods=['POST'])
def reduce_stock(id):
    medicine = Medicine.query.get_or_404(id)
    data = request.json
    amount = data.get('amount', 1)
    
    if amount <= 0:
        return jsonify({'error': '销售数量必须大于0'}), 400
    
    if medicine.stock >= amount:
        medicine.stock -= amount
        db.session.commit()
        return jsonify(medicine.to_dict())
    else:
        return jsonify({'error': f'库存不足！当前只有 {medicine.stock} {medicine.unit}'}), 400

@app.route('/api/medicines/<int:id>', methods=['DELETE'])
def delete_medicine(id):
    medicine = Medicine.query.get_or_404(id)
    db.session.delete(medicine)
    db.session.commit()
    return jsonify({'message': '删除成功'}), 200

@app.route('/api/medicines/low-stock', methods=['GET'])
def get_low_stock():
    low_stock_meds = Medicine.query.filter(Medicine.stock <= Medicine.min_stock).order_by(Medicine.stock.asc()).all()
    return jsonify([med.to_dict() for med in low_stock_meds])

@app.route('/api/medicines/expiring-soon', methods=['GET'])
def get_expiring_soon():
    today = datetime.now().date()
    three_months_later = today + timedelta(days=90)
    expiring_meds = Medicine.query.filter(
        Medicine.expiry_date.isnot(None),
        Medicine.expiry_date <= three_months_later,
        Medicine.expiry_date >= today
    ).order_by(Medicine.expiry_date.asc()).all()
    return jsonify([med.to_dict() for med in expiring_meds])

@app.route('/api/medicines/expired', methods=['GET'])
def get_expired():
    today = datetime.now().date()
    expired_meds = Medicine.query.filter(
        Medicine.expiry_date.isnot(None),
        Medicine.expiry_date < today
    ).order_by(Medicine.expiry_date.desc()).all()
    return jsonify([med.to_dict() for med in expired_meds])

@app.route('/api/purchase-order', methods=['GET'])
def get_purchase_order():
    low_stock_meds = Medicine.query.filter(
        Medicine.stock <= Medicine.min_stock
    ).order_by(Medicine.supplier_id, Medicine.stock.asc()).all()
    
    grouped = {}
    for med in low_stock_meds:
        supplier_id = med.supplier_id
        if supplier_id not in grouped:
            supplier_name = '无供应商'
            supplier_phone = ''
            supplier_contact = ''
            if med.supplier:
                supplier_name = med.supplier.name
                supplier_phone = med.supplier.phone or ''
                supplier_contact = med.supplier.contact or ''
            
            grouped[supplier_id] = {
                'supplier': {
                    'id': supplier_id,
                    'name': supplier_name,
                    'phone': supplier_phone,
                    'contact': supplier_contact
                },
                'medicines': [],
                'total_items': 0,
                'estimated_total': 0
            }
        
        quantity_needed = max(med.min_stock * 2 - med.stock, med.min_stock)
        
        grouped[supplier_id]['medicines'].append({
            'id': med.id,
            'name': med.name,
            'current_stock': med.stock,
            'min_stock': med.min_stock,
            'unit': med.unit,
            'quantity_needed': quantity_needed,
            'cost_price': med.cost_price,
            'estimated_cost': round(quantity_needed * med.cost_price, 2) if med.cost_price else 0
        })
        grouped[supplier_id]['total_items'] += 1
        if med.cost_price:
            grouped[supplier_id]['estimated_total'] += quantity_needed * med.cost_price
    
    for key in grouped:
        grouped[key]['estimated_total'] = round(grouped[key]['estimated_total'], 2)
    
    result = list(grouped.values())
    result.sort(key=lambda x: x['supplier']['name'])
    
    total_medicines = sum(g['total_items'] for g in result)
    total_estimated = round(sum(g['estimated_total'] for g in result), 2)
    
    return jsonify({
        'groups': result,
        'total_medicines': total_medicines,
        'total_estimated': total_estimated,
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/stats', methods=['GET'])
def get_stats():
    total_medicines = Medicine.query.count()
    low_stock_count = Medicine.query.filter(Medicine.stock <= Medicine.min_stock).count()
    total_stock = db.session.query(func.sum(Medicine.stock)).scalar() or 0
    
    today = datetime.now().date()
    three_months_later = today + timedelta(days=90)
    expiring_soon_count = Medicine.query.filter(
        Medicine.expiry_date.isnot(None),
        Medicine.expiry_date <= three_months_later,
        Medicine.expiry_date >= today
    ).count()
    expired_count = Medicine.query.filter(
        Medicine.expiry_date.isnot(None),
        Medicine.expiry_date < today
    ).count()
    
    total_inventory_value = db.session.query(
        func.sum(Medicine.stock * Medicine.cost_price)
    ).scalar() or 0
    
    return jsonify({
        'total_medicines': total_medicines,
        'low_stock_count': low_stock_count,
        'total_stock': total_stock,
        'expiring_soon_count': expiring_soon_count,
        'expired_count': expired_count,
        'total_inventory_value': round(total_inventory_value, 2)
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
