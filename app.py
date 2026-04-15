from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'your-secret-key-here')

# MongoDB Connection
MONGO_URI = "mongodb+srv://shreevedha:Shreevedha%40123@cluster0.ocpfdks.mongodb.net/Shreevedhadb?retryWrites=true&w=majority&appName=Cluster0"

client = MongoClient(MONGO_URI)

# Your Atlas DB name
db = client['Shreevedhadb']

products_collection = db['products']
sales_collection = db['sales']

# Routes
@app.route('/')
def index():
    """Home page with dashboard"""
    total_products = products_collection.count_documents({})
    low_stock = products_collection.count_documents({"quantity": {"$lt": 10}})
    total_sales = sales_collection.count_documents({})
    
    # Get recent sales
    recent_sales = list(sales_collection.find().sort("date", -1).limit(5))
    
    return render_template('index.html', 
                         total_products=total_products,
                         low_stock=low_stock,
                         total_sales=total_sales,
                         recent_sales=recent_sales)

@app.route('/products')
def products():
    """Display all products"""
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    
    query = {}
    if search:
        query['name'] = {'$regex': search, '$options': 'i'}
    if category:
        query['category'] = category
    
    all_products = list(products_collection.find(query))
    categories = products_collection.distinct('category')
    
    return render_template('products.html', 
                         products=all_products,
                         categories=categories,
                         search=search,
                         category=category)

@app.route('/add_product', methods=['GET', 'POST'])
def add_product():
    """Add new product"""
    if request.method == 'POST':
        product = {
            'name': request.form['name'],
            'category': request.form['category'],
            'price': float(request.form['price']),
            'quantity': int(request.form['quantity']),
            'description': request.form['description'],
            'created_at': datetime.now(),
            'updated_at': datetime.now()
        }
        
        products_collection.insert_one(product)
        flash('Product added successfully!', 'success')
        return redirect(url_for('products'))
    
    return render_template('add_product.html')

@app.route('/edit_product/<product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    """Edit existing product"""
    from bson.objectid import ObjectId
    
    if request.method == 'POST':
        updated_product = {
            'name': request.form['name'],
            'category': request.form['category'],
            'price': float(request.form['price']),
            'quantity': int(request.form['quantity']),
            'description': request.form['description'],
            'updated_at': datetime.now()
        }
        
        products_collection.update_one(
            {'_id': ObjectId(product_id)},
            {'$set': updated_product}
        )
        flash('Product updated successfully!', 'success')
        return redirect(url_for('products'))
    
    product = products_collection.find_one({'_id': ObjectId(product_id)})
    return render_template('edit_product.html', product=product)

@app.route('/delete_product/<product_id>')
def delete_product(product_id):
    """Delete a product"""
    from bson.objectid import ObjectId
    
    products_collection.delete_one({'_id': ObjectId(product_id)})
    flash('Product deleted successfully!', 'success')
    return redirect(url_for('products'))

@app.route('/sales', methods=['GET', 'POST'])
def sales():
    """Record and view sales"""
    from bson.objectid import ObjectId
    
    if request.method == 'POST':
        product_id = request.form['product_id']
        quantity_sold = int(request.form['quantity'])
        
        # Get product details
        product = products_collection.find_one({'_id': ObjectId(product_id)})
        
        if product and product['quantity'] >= quantity_sold:
            # Update product quantity
            new_quantity = product['quantity'] - quantity_sold
            products_collection.update_one(
                {'_id': ObjectId(product_id)},
                {'$set': {'quantity': new_quantity, 'updated_at': datetime.now()}}
            )
            
            # Record sale
            sale = {
                'product_id': product_id,
                'product_name': product['name'],
                'quantity': quantity_sold,
                'price': product['price'],
                'total_amount': product['price'] * quantity_sold,
                'date': datetime.now()
            }
            sales_collection.insert_one(sale)
            flash('Sale recorded successfully!', 'success')
        else:
            flash('Insufficient stock!', 'danger')
        
        return redirect(url_for('sales'))
    
    # GET request - display sales form and history
    products_list = list(products_collection.find({'quantity': {'$gt': 0}}))
    sales_history = list(sales_collection.find().sort('date', -1).limit(50))
    
    # Calculate total sales amount
    total_sales_amount = sum(sale['total_amount'] for sale in sales_history)
    
    return render_template('sales.html', 
                         products=products_list,
                         sales_history=sales_history,
                         total_sales_amount=total_sales_amount)

@app.route('/reports')
def reports():
    """Generate reports"""
    # Get statistics
    total_products = products_collection.count_documents({})
    total_value = sum(product['price'] * product['quantity'] 
                     for product in products_collection.find())
    
    # Category-wise product count
    pipeline = [
        {'$group': {'_id': '$category', 'count': {'$sum': 1}}}
    ]
    category_stats = list(products_collection.aggregate(pipeline))
    
    # Low stock products
    low_stock_products = list(products_collection.find({'quantity': {'$lt': 10}}))
    
    # Daily sales (last 7 days)
    seven_days_ago = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    daily_sales = list(sales_collection.find({'date': {'$gte': seven_days_ago}}))
    
    return render_template('reports.html',
                         total_products=total_products,
                         total_value=total_value,
                         category_stats=category_stats,
                         low_stock_products=low_stock_products,
                         daily_sales=daily_sales)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
