from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3
import uuid
import os
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SECRET_KEY'] = 'class-notification-secret-key-2024-v2'

DATABASE = 'class_notifications.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def get_current_semester():
    now = datetime.now()
    year = now.year
    month = now.month
    if 2 <= month <= 7:
        school_year = f"{year-1}-{year}"
        semester = 2
    else:
        school_year = f"{year}-{year+1}"
        semester = 1
    return school_year, semester

def init_db():
    if os.path.exists(DATABASE):
        os.remove(DATABASE)
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        school_year TEXT NOT NULL,
        semester INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(name, school_year, semester)
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        parent_name TEXT,
        parent_phone TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (class_id) REFERENCES classes (id) ON DELETE CASCADE,
        UNIQUE(class_id, name)
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        share_token TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (class_id) REFERENCES classes (id) ON DELETE CASCADE
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE confirmations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        notification_id INTEGER NOT NULL,
        student_id INTEGER NOT NULL,
        student_name TEXT NOT NULL,
        parent_name TEXT,
        confirmed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (notification_id) REFERENCES notifications (id) ON DELETE CASCADE,
        FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
        UNIQUE(notification_id, student_id)
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        notification_id INTEGER NOT NULL,
        student_id INTEGER NOT NULL,
        reminder_type TEXT NOT NULL,
        sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (notification_id) REFERENCES notifications (id) ON DELETE CASCADE,
        FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE parent_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_name TEXT NOT NULL,
        session_token TEXT UNIQUE NOT NULL,
        last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    school_year, semester = get_current_semester()
    sample_classes = [
        ("一年级(1)班", school_year, semester),
        ("一年级(2)班", school_year, semester),
        ("二年级(1)班", school_year, semester),
    ]
    
    for class_name, sy, sem in sample_classes:
        cursor.execute('''
            INSERT INTO classes (name, school_year, semester, created_at)
            VALUES (?, ?, ?, ?)
        ''', (class_name, sy, sem, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        class_id = cursor.lastrowid
        
        sample_students = [
            ("张三", "张三爸爸", "13800138001"),
            ("李四", "李四妈妈", "13800138002"),
            ("王五", "王五爸爸", "13800138003"),
            ("赵六", "赵六妈妈", "13800138004"),
            ("钱七", "钱七爸爸", "13800138005"),
        ]
        
        for student_name, parent_name, parent_phone in sample_students:
            cursor.execute('''
                INSERT INTO students (class_id, name, parent_name, parent_phone, created_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (class_id, student_name, parent_name, parent_phone, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    
    conn.commit()
    conn.close()
    print("数据库初始化完成！已创建示例班级和学生。")

def init_db_if_not_exists():
    if not os.path.exists(DATABASE):
        init_db()

@app.route('/')
def index():
    return redirect(url_for('teacher_dashboard'))

@app.route('/teacher')
def teacher_dashboard():
    return render_template('teacher_dashboard_v2.html')

@app.route('/teacher/classes')
def get_classes():
    conn = get_db()
    cursor = conn.cursor()
    
    school_year, semester = get_current_semester()
    
    cursor.execute('''
        SELECT c.id, c.name, c.school_year, c.semester, c.created_at,
               (SELECT COUNT(*) FROM students s WHERE s.class_id = c.id) as student_count
        FROM classes c
        WHERE c.school_year = ? AND c.semester = ?
        ORDER BY c.name
    ''', (school_year, semester))
    
    classes = cursor.fetchall()
    conn.close()
    
    result = []
    for row in classes:
        result.append({
            'id': row[0],
            'name': row[1],
            'school_year': row[2],
            'semester': row[3],
            'created_at': row[4],
            'student_count': row[5]
        })
    
    return jsonify({'success': True, 'classes': result, 'current_school_year': school_year, 'current_semester': semester})

@app.route('/teacher/class', methods=['POST'])
def create_class():
    data = request.json if request.is_json else request.form
    name = data.get('name', '').strip()
    school_year = data.get('school_year', '')
    semester = data.get('semester', 1)
    
    if not name:
        return jsonify({'success': False, 'message': '班级名称不能为空'}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO classes (name, school_year, semester, created_at)
            VALUES (?, ?, ?, ?)
        ''', (name, school_year, semester, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        class_id = cursor.lastrowid
        conn.close()
        return jsonify({'success': True, 'class_id': class_id})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'success': False, 'message': '该班级已存在'}), 400
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/teacher/class/<int:class_id>', methods=['DELETE'])
def delete_class(class_id):
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT id FROM classes WHERE id = ?', (class_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': '班级不存在'}), 404
        
        cursor.execute('DELETE FROM classes WHERE id = ?', (class_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/teacher/class/<int:class_id>/students')
def get_class_students(class_id):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, name, parent_name, parent_phone, created_at
        FROM students
        WHERE class_id = ?
        ORDER BY name
    ''', (class_id,))
    
    students = cursor.fetchall()
    conn.close()
    
    result = []
    for row in students:
        result.append({
            'id': row[0],
            'name': row[1],
            'parent_name': row[2],
            'parent_phone': row[3],
            'created_at': row[4]
        })
    
    return jsonify({'success': True, 'students': result})

@app.route('/teacher/class/<int:class_id>/student', methods=['POST'])
def add_student(class_id):
    data = request.json if request.is_json else request.form
    name = data.get('name', '').strip()
    parent_name = data.get('parent_name', '').strip()
    parent_phone = data.get('parent_phone', '').strip()
    
    if not name:
        return jsonify({'success': False, 'message': '学生姓名不能为空'}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO students (class_id, name, parent_name, parent_phone, created_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (class_id, name, parent_name, parent_phone, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        student_id = cursor.lastrowid
        conn.close()
        return jsonify({'success': True, 'student_id': student_id})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'success': False, 'message': '该学生已存在'}), 400
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/teacher/student/<int:student_id>', methods=['DELETE'])
def delete_student(student_id):
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT id FROM students WHERE id = ?', (student_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': '学生不存在'}), 404
        
        cursor.execute('DELETE FROM students WHERE id = ?', (student_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/teacher/notification', methods=['POST'])
def create_notification():
    data = request.json if request.is_json else request.form
    class_id = data.get('class_id')
    title = data.get('title', '').strip()
    content = data.get('content', '').strip()
    
    if not class_id or not title or not content:
        return jsonify({'success': False, 'message': '班级、标题和内容不能为空'}), 400
    
    share_token = uuid.uuid4().hex[:12]
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO notifications (class_id, title, content, share_token, created_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (class_id, title, content, share_token, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        notification_id = cursor.lastrowid
        conn.close()
        return jsonify({
            'success': True,
            'notification_id': notification_id,
            'share_token': share_token
        })
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/teacher/notifications')
def get_notifications():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT n.id, n.class_id, n.title, n.content, n.created_at, n.share_token,
               c.name as class_name, c.school_year, c.semester,
               (SELECT COUNT(*) FROM confirmations cf WHERE cf.notification_id = n.id) as confirmed_count,
               (SELECT COUNT(*) FROM students s WHERE s.class_id = n.class_id) as total_count
        FROM notifications n
        JOIN classes c ON n.class_id = c.id
        ORDER BY n.id DESC
    ''')
    
    notifications = cursor.fetchall()
    conn.close()
    
    result = []
    for row in notifications:
        result.append({
            'id': row[0],
            'class_id': row[1],
            'title': row[2],
            'content': row[3],
            'created_at': row[4],
            'share_token': row[5],
            'class_name': row[6],
            'school_year': row[7],
            'semester': row[8],
            'confirmed_count': row[9],
            'total_count': row[10]
        })
    
    return jsonify({'success': True, 'notifications': result})

@app.route('/teacher/notification/<int:notification_id>')
def notification_detail_page(notification_id):
    return render_template('notification_detail_v2.html')

@app.route('/api/notification/<int:notification_id>')
def notification_detail_api(notification_id):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT n.id, n.class_id, n.title, n.content, n.created_at, n.share_token,
               c.name as class_name, c.school_year, c.semester
        FROM notifications n
        JOIN classes c ON n.class_id = c.id
        WHERE n.id = ?
    ''', (notification_id,))
    
    notification = cursor.fetchone()
    
    if not notification:
        conn.close()
        return jsonify({'success': False, 'message': '通知不存在'}), 404
    
    class_id = notification[1]
    
    cursor.execute('''
        SELECT s.id, s.name, s.parent_name, s.parent_phone,
               cf.id as confirmation_id, cf.confirmed_at
        FROM students s
        LEFT JOIN confirmations cf ON s.id = cf.student_id AND cf.notification_id = ?
        WHERE s.class_id = ?
        ORDER BY s.name
    ''', (notification_id, class_id))
    
    students = cursor.fetchall()
    conn.close()
    
    now = datetime.now()
    
    confirmed_list = []
    unconfirmed_list = []
    
    for row in students:
        student_data = {
            'id': row[0],
            'name': row[1],
            'parent_name': row[2],
            'parent_phone': row[3],
            'confirmed': row[4] is not None,
            'confirmed_at': row[5]
        }
        
        if row[4] is not None:
            confirmed_list.append(student_data)
        else:
            created_time = datetime.strptime(notification[4], '%Y-%m-%d %H:%M:%S')
            time_diff = now - created_time
            hours = int(time_diff.total_seconds() // 3600)
            days = int(hours // 24)
            
            if days > 0:
                student_data['time_since'] = f'{days}天'
            elif hours > 0:
                student_data['time_since'] = f'{hours}小时'
            else:
                student_data['time_since'] = '刚刚'
            
            unconfirmed_list.append(student_data)
    
    notification_data = {
        'id': notification[0],
        'class_id': notification[1],
        'title': notification[2],
        'content': notification[3],
        'created_at': notification[4],
        'share_token': notification[5],
        'class_name': notification[6],
        'school_year': notification[7],
        'semester': notification[8],
        'confirmed_count': len(confirmed_list),
        'unconfirmed_count': len(unconfirmed_list),
        'total_count': len(confirmed_list) + len(unconfirmed_list)
    }
    
    return jsonify({
        'success': True,
        'notification': notification_data,
        'confirmed': confirmed_list,
        'unconfirmed': unconfirmed_list
    })

@app.route('/teacher/notification/<int:notification_id>/remind', methods=['POST'])
def send_reminder(notification_id):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT n.id, n.class_id, n.title
        FROM notifications n
        WHERE n.id = ?
    ''', (notification_id,))
    
    notification = cursor.fetchone()
    
    if not notification:
        conn.close()
        return jsonify({'success': False, 'message': '通知不存在'}), 404
    
    class_id = notification[1]
    
    cursor.execute('''
        SELECT s.id, s.name, s.parent_name
        FROM students s
        WHERE s.class_id = ? AND s.id NOT IN (
            SELECT student_id FROM confirmations WHERE notification_id = ?
        )
    ''', (class_id, notification_id))
    
    unconfirmed_students = cursor.fetchall()
    
    if not unconfirmed_students:
        conn.close()
        return jsonify({'success': False, 'message': '没有需要提醒的家长'}), 400
    
    reminder_count = 0
    for student in unconfirmed_students:
        cursor.execute('''
            INSERT INTO reminders (notification_id, student_id, reminder_type, sent_at)
            VALUES (?, ?, ?, ?)
        ''', (notification_id, student[0], 'one-click', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        reminder_count += 1
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': f'已向 {reminder_count} 位家长发送提醒',
        'reminded_count': reminder_count
    })

@app.route('/teacher/notification/<int:notification_id>', methods=['DELETE'])
def delete_notification(notification_id):
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT id FROM notifications WHERE id = ?', (notification_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': '通知不存在'}), 404
        
        cursor.execute('DELETE FROM reminders WHERE notification_id = ?', (notification_id,))
        cursor.execute('DELETE FROM confirmations WHERE notification_id = ?', (notification_id,))
        cursor.execute('DELETE FROM notifications WHERE id = ?', (notification_id,))
        
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/confirm/<share_token>', methods=['GET', 'POST'])
def confirm_notification(share_token):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT n.id, n.class_id, n.title, n.content, n.created_at, c.name as class_name
        FROM notifications n
        JOIN classes c ON n.class_id = c.id
        WHERE n.share_token = ?
    ''', (share_token,))
    
    notification = cursor.fetchone()
    
    if not notification:
        conn.close()
        return render_template('error.html', message='通知链接无效或已过期')
    
    class_id = notification[1]
    
    cursor.execute('''
        SELECT id, name, parent_name
        FROM students
        WHERE class_id = ?
        ORDER BY name
    ''', (class_id,))
    
    students = cursor.fetchall()
    
    student_list = [{'id': s[0], 'name': s[1], 'parent_name': s[2]} for s in students]
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        student_name = request.form.get('student_name', '').strip()
        parent_name = request.form.get('parent_name', '').strip()
        
        if not student_id and not student_name:
            conn.close()
            return jsonify({'success': False, 'message': '请选择或输入孩子姓名'}), 400
        
        if student_id:
            cursor.execute('SELECT id, name FROM students WHERE id = ?', (student_id,))
            student = cursor.fetchone()
            if student:
                student_name = student[1]
        else:
            cursor.execute('SELECT id FROM students WHERE class_id = ? AND name = ?', (class_id, student_name))
            existing = cursor.fetchone()
            if existing:
                student_id = existing[0]
            else:
                cursor.execute('''
                    INSERT INTO students (class_id, name, parent_name, created_at)
                    VALUES (?, ?, ?, ?)
                ''', (class_id, student_name, parent_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
                student_id = cursor.lastrowid
        
        try:
            cursor.execute('''
                SELECT id FROM confirmations 
                WHERE notification_id = ? AND student_id = ?
            ''', (notification[0], student_id))
            
            if cursor.fetchone():
                conn.close()
                return jsonify({'success': False, 'message': '该学生已确认过了'}), 400
            
            cursor.execute('''
                INSERT INTO confirmations (notification_id, student_id, student_name, parent_name, confirmed_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (notification[0], student_id, student_name, parent_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            conn.commit()
            conn.close()
            return jsonify({'success': True, 'message': '确认成功！'})
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'success': False, 'message': '该学生已确认过了'}), 400
        except Exception as e:
            conn.rollback()
            conn.close()
            return jsonify({'success': False, 'message': str(e)}), 500
    
    conn.close()
    
    notification_data = {
        'id': notification[0],
        'class_id': notification[1],
        'title': notification[2],
        'content': notification[3],
        'created_at': notification[4],
        'class_name': notification[5],
        'share_token': share_token
    }
    
    return render_template('confirm_notification_v2.html', notification=notification_data, students=student_list)

@app.route('/parent')
def parent_portal():
    return render_template('parent_portal.html')

@app.route('/api/parent/login', methods=['POST'])
def parent_login():
    student_name = request.json.get('student_name', '').strip() if request.is_json else request.form.get('student_name', '').strip()
    
    if not student_name:
        return jsonify({'success': False, 'message': '请输入孩子姓名'}), 400
    
    session_token = uuid.uuid4().hex
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO parent_sessions (student_name, session_token, last_accessed, created_at)
        VALUES (?, ?, ?, ?)
    ''', (student_name, session_token, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'session_token': session_token,
        'student_name': student_name
    })

@app.route('/api/parent/notifications')
def get_parent_notifications():
    student_name = request.args.get('student_name', '')
    school_year = request.args.get('school_year', '')
    semester = request.args.get('semester', '')
    
    if not student_name:
        return jsonify({'success': False, 'message': '请先登录'}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    query = '''
        SELECT n.id, n.class_id, n.title, n.content, n.created_at, n.share_token,
               c.name as class_name, c.school_year, c.semester,
               cf.id as confirmation_id, cf.confirmed_at
        FROM students s
        JOIN classes c ON s.class_id = c.id
        JOIN notifications n ON n.class_id = c.id
        LEFT JOIN confirmations cf ON cf.notification_id = n.id AND cf.student_id = s.id
        WHERE s.name = ?
    '''
    params = [student_name]
    
    if school_year:
        query += ' AND c.school_year = ?'
        params.append(school_year)
    
    if semester:
        query += ' AND c.semester = ?'
        params.append(semester)
    
    query += ' ORDER BY n.id DESC'
    
    cursor.execute(query, params)
    notifications = cursor.fetchall()
    
    cursor.execute('''
        SELECT DISTINCT c.school_year, c.semester
        FROM students s
        JOIN classes c ON s.class_id = c.id
        WHERE s.name = ?
        ORDER BY c.school_year DESC, c.semester DESC
    ''', (student_name,))
    
    semesters = cursor.fetchall()
    conn.close()
    
    result = []
    for row in notifications:
        result.append({
            'id': row[0],
            'class_id': row[1],
            'title': row[2],
            'content': row[3],
            'created_at': row[4],
            'share_token': row[5],
            'class_name': row[6],
            'school_year': row[7],
            'semester': row[8],
            'confirmed': row[9] is not None,
            'confirmed_at': row[10]
        })
    
    semester_list = [{'school_year': s[0], 'semester': s[1]} for s in semesters]
    
    return jsonify({
        'success': True,
        'notifications': result,
        'available_semesters': semester_list
    })

@app.route('/api/school-years')
def get_school_years():
    current_year = datetime.now().year
    years = []
    for i in range(5):
        year = current_year - i
        years.append({
            'school_year': f'{year-1}-{year}',
            'semesters': [1, 2]
        })
    return jsonify({'success': True, 'school_years': years})

import logging
logging.basicConfig(level=logging.INFO)

if __name__ == '__main__':
    if not os.path.exists(DATABASE):
        init_db()
    else:
        logging.info(f'数据库已存在: {DATABASE}')
    logging.info('Starting Flask app on port 5001...')
    logging.info(f'Routes: {[rule.rule for rule in app.url_map.iter_rules()]}')
    app.run(debug=False, host='127.0.0.1', port=5001)
