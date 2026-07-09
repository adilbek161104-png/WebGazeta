import os
import json
import uuid
from flask import Flask, request, render_template, send_from_directory, redirect, url_for, flash, session
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_gazeta_v2'  # Required for flash and sessions

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if os.environ.get('VERCEL') == '1':
    UPLOAD_FOLDER = '/tmp/uploads'
    DB_FILE = '/tmp/database.json'
else:
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    DB_FILE = os.path.join(BASE_DIR, 'database.json')

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Initialize database and default admin
def init_db():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump({
                "_admin": {
                    "username": "admin",
                    "password": "123"
                }
            }, f, indent=4)
    else:
        # ensure _admin exists for backward compatibility
        db = get_db()
        if "_admin" not in db:
            db["_admin"] = {"username": "admin", "password": "123"}
            save_db(db)

def get_db():
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

init_db()

def is_logged_in():
    return session.get('logged_in') is True

@app.route('/')
def index():
    return redirect(url_for('admin'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        db = get_db()
        admin_creds = db.get("_admin", {"username": "admin", "password": "123"})
        
        if username == admin_creds['username'] and password == admin_creds['password']:
            session['logged_in'] = True
            return redirect(url_for('admin'))
        else:
            return render_template('login.html', error='Login yoki parol xato!')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if not is_logged_in():
        return redirect(url_for('login'))
        
    db = get_db()
    
    if request.method == 'POST':
        new_username = request.form.get('username')
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not new_username or not new_password:
            return render_template('settings.html', error="Barcha maydonlarni to'ldiring!")
            
        if new_password != confirm_password:
            return render_template('settings.html', error="Parollar mos kelmadi!")
            
        db["_admin"]["username"] = new_username
        db["_admin"]["password"] = new_password
        save_db(db)
        
        return render_template('settings.html', success="Ma'lumotlar muvaffaqiyatli yangilandi!")
        
    return render_template('settings.html', current_user=db["_admin"]["username"])

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if not is_logged_in():
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form.get('title')
        if 'pdf_file' not in request.files:
            return render_template('admin.html', error='Fayl tanlanmadi', papers=get_papers())
        
        file = request.files['pdf_file']
        if file.filename == '':
            return render_template('admin.html', error='Fayl tanlanmadi', papers=get_papers())
            
        if file and file.filename.endswith('.pdf'):
            filename = secure_filename(file.filename)
            file_id = str(uuid.uuid4())
            # Save file with UUID to prevent overwriting
            safe_filename = f"{file_id}_{filename}"
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], safe_filename)
            file.save(file_path)
            
            db = get_db()
            db[file_id] = {
                'title': title or 'Yangi gazeta',
                'filename': safe_filename,
                'id': file_id
            }
            save_db(db)
            return render_template('admin.html', success='Gazeta muvaffaqiyatli yuklandi!', papers=get_papers())
            
    return render_template('admin.html', papers=get_papers())

def get_papers():
    db = get_db()
    # Return all keys except _admin
    return {k: v for k, v in db.items() if k != "_admin"}

@app.route('/delete/<file_id>', methods=['POST'])
def delete_gazeta(file_id):
    if not is_logged_in():
        return redirect(url_for('login'))
    
    db = get_db()
    if file_id in db and file_id != "_admin":
        # Delete the physical file
        filename = db[file_id].get('filename', '')
        if filename:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if os.path.exists(file_path):
                os.remove(file_path)
        # Remove from database
        del db[file_id]
        save_db(db)
        flash('Gazeta muvaffaqiyatli o\'chirildi!', 'success')
    else:
        flash('Gazeta topilmadi!', 'error')
    
    return redirect(url_for('admin'))

@app.route('/view/<file_id>')
def view_gazeta(file_id):
    db = get_db()
    if file_id not in db or file_id == "_admin":
        return "Gazeta topilmadi", 404
        
    paper = db[file_id]
    pdf_url = url_for('uploaded_file', filename=paper['filename'])
    return render_template('view.html', paper=paper, pdf_url=pdf_url)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True, port=5000, host='0.0.0.0')
