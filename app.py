from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3
import uuid
import os
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'class-notification-secret-key-2024'

DATABASE = 'notifications.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def init_db_if_not_exists():
    if not os.path.exists(DATABASE):
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
        CREATE TABLE notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            share_token TEXT UNIQUE NOT NULL
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE confirmations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notification_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            parent_name TEXT,
            confirmed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (notification_id) REFERENCES notifications (id),
            UNIQUE(notification_id, student_name)
        )
        ''')
        
        conn.commit()
        conn.close()

@app.route('/')
def index():
    return redirect(url_for('teacher_dashboard'))

@app.route('/teacher')
def teacher_dashboard():
    return render_template('teacher_dashboard.html')

@app.route('/teacher/create', methods=['GET', 'POST'])
def create_notification():
    if request.method == 'POST':
        title = request.form.get('title', '')
        content = request.form.get('content', '')
        
        if not title or not content:
            return jsonify({'success': False, 'message': '标题和内容不能为空'}), 400
        
        share_token = uuid.uuid4().hex[:12]
        
        conn = get_db()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO notifications (title, content, share_token, created_at)
                VALUES (?, ?, ?, ?)
            ''', (title, content, share_token, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            conn.commit()
            
            notification_id = cursor.lastrowid
            return jsonify({
                'success': True,
                'notification_id': notification_id,
                'share_token': share_token
            })
        except Exception as e:
            conn.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500
        finally:
            conn.close()
    
    return render_template('create_notification.html')

@app.route('/teacher/notifications')
def get_notifications():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT n.*, 
               (SELECT COUNT(*) FROM confirmations c WHERE c.notification_id = n.id) as confirmed_count
        FROM notifications n
        ORDER BY n.id DESC
    ''')
    
    notifications = cursor.fetchall()
    conn.close()
    
    result = []
    for row in notifications:
        result.append({
            'id': row[0],
            'title': row[1],
            'content': row[2],
            'created_at': row[3],
            'share_token': row[4],
            'confirmed_count': row[5]
        })
    
    return jsonify({'success': True, 'notifications': result})

@app.route('/teacher/notification/<int:notification_id>')
def notification_detail_page(notification_id):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, title, content, created_at, share_token
        FROM notifications
        WHERE id = ?
    ''', (notification_id,))
    
    notification = cursor.fetchone()
    conn.close()
    
    if not notification:
        return render_template('error.html', message='通知不存在')
    
    return render_template('notification_detail.html')

@app.route('/api/notification/<int:notification_id>')
def notification_detail_api(notification_id):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, title, content, created_at, share_token
        FROM notifications
        WHERE id = ?
    ''', (notification_id,))
    
    notification = cursor.fetchone()
    
    if not notification:
        conn.close()
        return jsonify({'success': False, 'message': '通知不存在'}), 404
    
    cursor.execute('''
        SELECT id, student_name, parent_name, confirmed_at
        FROM confirmations
        WHERE notification_id = ?
        ORDER BY confirmed_at ASC
    ''', (notification_id,))
    
    confirmations = cursor.fetchall()
    conn.close()
    
    notification_data = {
        'id': notification[0],
        'title': notification[1],
        'content': notification[2],
        'created_at': notification[3],
        'share_token': notification[4]
    }
    
    confirmations_data = []
    for row in confirmations:
        confirmations_data.append({
            'id': row[0],
            'student_name': row[1],
            'parent_name': row[2],
            'confirmed_at': row[3]
        })
    
    return jsonify({
        'success': True,
        'notification': notification_data,
        'confirmations': confirmations_data
    })

@app.route('/confirm/<share_token>', methods=['GET', 'POST'])
def confirm_notification(share_token):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, title, content, created_at
        FROM notifications
        WHERE share_token = ?
    ''', (share_token,))
    
    notification = cursor.fetchone()
    
    if not notification:
        conn.close()
        return render_template('error.html', message='通知链接无效或已过期')
    
    if request.method == 'POST':
        student_name = request.form.get('student_name', '').strip()
        parent_name = request.form.get('parent_name', '').strip()
        
        if not student_name:
            conn.close()
            return jsonify({'success': False, 'message': '请输入孩子姓名'}), 400
        
        try:
            cursor.execute('''
                SELECT id FROM confirmations 
                WHERE notification_id = ? AND student_name = ?
            ''', (notification[0], student_name))
            
            if cursor.fetchone():
                conn.close()
                return jsonify({'success': False, 'message': '该学生已确认过了'}), 400
            
            cursor.execute('''
                INSERT INTO confirmations (notification_id, student_name, parent_name, confirmed_at)
                VALUES (?, ?, ?, ?)
            ''', (notification[0], student_name, parent_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            conn.commit()
            conn.close()
            return jsonify({'success': True, 'message': '确认成功！'})
        except Exception as e:
            conn.rollback()
            conn.close()
            return jsonify({'success': False, 'message': str(e)}), 500
    
    conn.close()
    
    notification_data = {
        'id': notification[0],
        'title': notification[1],
        'content': notification[2],
        'created_at': notification[3],
        'share_token': share_token
    }
    
    return render_template('confirm_notification.html', notification=notification_data)

@app.route('/api/confirmations/<share_token>')
def get_confirmations_api(share_token):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id FROM notifications WHERE share_token = ?
    ''', (share_token,))
    
    notification = cursor.fetchone()
    
    if not notification:
        conn.close()
        return jsonify({'success': False, 'message': '通知不存在'}), 404
    
    notification_id = notification[0]
    
    cursor.execute('''
        SELECT id, student_name, parent_name, confirmed_at
        FROM confirmations
        WHERE notification_id = ?
        ORDER BY confirmed_at ASC
    ''', (notification_id,))
    
    confirmations = cursor.fetchall()
    conn.close()
    
    confirmations_data = []
    for row in confirmations:
        confirmations_data.append({
            'id': row[0],
            'student_name': row[1],
            'parent_name': row[2],
            'confirmed_at': row[3]
        })
    
    return jsonify({'success': True, 'confirmations': confirmations_data})

@app.route('/teacher/notification/<int:notification_id>', methods=['DELETE'])
def delete_notification(notification_id):
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT id FROM notifications WHERE id = ?', (notification_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': '通知不存在'}), 404
        
        cursor.execute('DELETE FROM confirmations WHERE notification_id = ?', (notification_id,))
        cursor.execute('DELETE FROM notifications WHERE id = ?', (notification_id,))
        
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        conn.rollback()
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

import logging
logging.basicConfig(level=logging.INFO)

if __name__ == '__main__':
    init_db_if_not_exists()
    logging.info('Starting Flask app on port 5001...')
    logging.info(f'Routes: {[rule.rule for rule in app.url_map.iter_rules()]}')
    app.run(debug=False, host='127.0.0.1', port=5001)
