import os
from flask import Flask, request, jsonify, render_template
import mysql.connector
from mysql.connector import Error as MySQLError
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', 'password'),
        database=os.getenv('DB_NAME', 'library_db')
    )

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/books', methods=['GET'])
def get_books():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM books')
    books = cursor.fetchall()
    conn.close()
    return jsonify(books)

@app.route('/api/books', methods=['POST'])
def add_book():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO books (title, author, genre, genre2, rating) VALUES (%s, %s, %s, %s, %s)', 
                   (data['title'], data['author'], data['genre'], data.get('genre2'), data['rating']))
    conn.commit()
    book_id = cursor.lastrowid
    conn.close()
    return jsonify({'id': book_id, 'message': 'Book added'})

@app.route('/api/books/<int:book_id>', methods=['PUT', 'DELETE'])
def manage_book(book_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'PUT':
        data = request.json
        cursor.execute('UPDATE books SET rating = %s WHERE id = %s', (data['rating'], book_id))
        msg = 'Rating updated'
    elif request.method == 'DELETE':
        cursor.execute('DELETE FROM books WHERE id = %s', (book_id,))
        msg = 'Book deleted'
    conn.commit()
    conn.close()
    return jsonify({'message': msg})

@app.route('/api/collections', methods=['GET', 'POST'])
def manage_collections():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        cursor.execute('SELECT * FROM collections')
        cols = cursor.fetchall()
        conn.close()
        return jsonify(cols)
    elif request.method == 'POST':
        name = request.json.get('name')
        cursor.execute('INSERT INTO collections (name) VALUES (%s)', (name,))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Collection created'})

@app.route('/api/collections/<int:col_id>/books', methods=['GET', 'POST'])
def collection_books(col_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        cursor.execute('''
            SELECT b.* FROM books b 
            JOIN book_collections bc ON b.id = bc.book_id 
            WHERE bc.collection_id = %s
        ''', (col_id,))
        books = cursor.fetchall()
        conn.close()
        return jsonify(books)
    elif request.method == 'POST':
        book_id = request.json.get('book_id')
        try:
            cursor.execute('INSERT INTO book_collections (book_id, collection_id) VALUES (%s, %s)', (book_id, col_id))
            conn.commit()
            msg = 'Book added to collection'
        except MySQLError as err:
            if err.errno == 1062:
                msg = 'Book is already in this collection'
            else:
                conn.close()
                return jsonify({'error': str(err)}), 500
        conn.close()
        return jsonify({'message': msg})

@app.route('/api/stats', methods=['GET'])
def get_stats():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('SELECT COUNT(*) as total_books, AVG(rating) as avg_rating FROM books')
    stats = cursor.fetchone()
    
    cursor.execute('SELECT genre, COUNT(*) as c, SUM(rating) as sum_rating FROM books GROUP BY genre')
    genres1 = cursor.fetchall()
    
    cursor.execute('SELECT genre2, COUNT(*) as c, SUM(rating) as sum_rating FROM books WHERE genre2 IS NOT NULL AND genre2 != "" GROUP BY genre2')
    genres2 = cursor.fetchall()
    
    conn.close()
    
    genre_data = {}
    for g in genres1:
        name = g['genre']
        genre_data.setdefault(name, {'count': 0, 'sum_rating': 0.0})
        genre_data[name]['count'] += g['c']
        genre_data[name]['sum_rating'] += float(g['sum_rating'] or 0.0)
        
    for g in genres2:
        name = g['genre2']
        genre_data.setdefault(name, {'count': 0, 'sum_rating': 0.0})
        genre_data[name]['count'] += g['c']
        genre_data[name]['sum_rating'] += float(g['sum_rating'] or 0.0)
        
    for name, data in genre_data.items():
        data['avg'] = data['sum_rating'] / data['count'] if data['count'] > 0 else 0.0
        
    stats['total_books'] = stats['total_books'] or 0
    stats['avg_rating'] = float(stats['avg_rating'] or 0.0)
    stats['genres'] = genre_data
    
    return jsonify(stats)

if __name__ == '__main__':
    port = int(os.getenv('FLASK_RUN_PORT', 5000))
    app.run(debug=True, port=port)
