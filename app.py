from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import os
from datetime import datetime
from werkzeug.utils import secure_filename
import pdfplumber
import re
import random

app = Flask(__name__)
app.config['SECRET_KEY'] = 'quiz-universe-2026-super-secret!'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 

os.makedirs('uploads', exist_ok=True)
os.makedirs('templates', exist_ok=True)
os.makedirs('static', exist_ok=True)

users = {}
documents = {}

def extract_pdf_text(filepath):
    """Extract text from PDF pages"""
    full_text = ""
    try:
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages[:10]:
                page_text = page.extract_text()
                if page_text:
                    full_text += page_text + "\n"
        print(f"📖 Extracted {len(full_text)} characters from PDF")
    except Exception as e:
        print(f"⚠️ PDF extraction warning: {e}")
        full_text = "Sample PDF content for question generation."
    return full_text

def generate_real_questions(text, num_questions=5):
    """🎯 Generate REAL questions from PDF with RANDOM correct answers"""
    # Split into sentences
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    
    questions = []
    letters = ['A', 'B', 'C', 'D']
    
    print(f"📚 Found {len(sentences)} sentences for questions")
    
    for i in range(min(num_questions, len(sentences))):
        if i < len(sentences):
            sentence = sentences[i]
            
          
            correct_idx = random.randint(0, 3)
            correct_letter = letters[correct_idx]
            
          
            words = re.findall(r'\b\w{4,}\b', sentence)[:8]  
            
            options = []
            for j in range(4):
                if j < len(words):
                    options.append(f'"{words[j]}..."')
                else:
                    options.append(f"Option {letters[j]}")
            
            options[correct_idx] = f'"{words[0] if len(words)>0 else "Key concept"}..."'
            
            question = {
                'id': i + 1,
                'question': f"What does your PDF say about: '{sentence[:70]}...'?",
                'option_a': options[0],
                'option_b': options[1],
                'option_c': options[2],
                'option_d': options[3],
                'correct_answer': correct_letter,
                'source': sentence[:100] + "..." if len(sentence) > 100 else sentence
            }
            
            questions.append(question)
            print(f"❓ Q{i+1}: '{question['question'][:50]}...' → Correct: {correct_letter}")
    
    return questions

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        
        if username and email and password:
            if username in users:
                flash('❌ Username already exists!', 'error')
            else:
                users[username] = {'email': email, 'password': password}
                flash('✅ Account created! Please login.', 'success')
                return redirect(url_for('login'))
        flash('❌ Please fill all fields correctly!', 'error')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if username in users and users[username]['password'] == password:
            flash('✅ Welcome to Quiz Universe!', 'success')
            return redirect(url_for('dashboard'))
        flash('❌ Invalid username or password!', 'error')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html', docs=list(documents.values()))

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        flash('❌ No file selected!', 'error')
        return redirect(url_for('dashboard'))
    
    file = request.files['file']
    if file.filename == '':
        flash('❌ No file selected!', 'error')
        return redirect(url_for('dashboard'))
    
    if file and file.filename.lower().endswith('.pdf'):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
      
        print(f"🚀 Processing PDF: {filename}")
        full_text = extract_pdf_text(filepath)
        questions = generate_real_questions(full_text, num_questions=5)
        
      
        doc_id = len(documents) + 1
        documents[doc_id] = {
            'id': doc_id,
            'original_name': filename,
            'filepath': filepath,
            'created_at': datetime.now().strftime('%b %d, %Y %H:%M'),
            'text_preview': full_text[:150] + "..." if len(full_text) > 150 else full_text,
            'questions': questions,
            'question_count': len(questions)
        }
        
        flash(f'✅ {filename} processed! ✨ {len(questions)} questions generated from your PDF!', 'success')
        print(f"✅ SUCCESS: {len(questions)} questions created")
    else:
        flash('❌ Please upload a PDF file only!', 'error')
    
    return redirect(url_for('dashboard'))

@app.route('/quiz/<int:doc_id>')
def quiz(doc_id):
    doc = documents.get(doc_id)
    if not doc:
        flash('❌ Document not found!', 'error')
        return redirect(url_for('dashboard'))
    
    questions = doc.get('questions', [])
    return render_template('quiz.html', doc=doc, questions=questions)

@app.route('/submit_quiz/<int:doc_id>', methods=['POST'])
def submit_quiz(doc_id):
    data = request.get_json()
    user_answers = data.get('answers', {})
    
    doc = documents.get(doc_id)
    if not doc or 'questions' not in doc:
        return jsonify({'score': 0, 'total': 0, 'percentage': 0})
    
    score = 0
    total = 0
    
    for q_id_str, user_answer in user_answers.items():
        question = next((q for q in doc['questions'] if str(q['id']) == q_id_str), None)
        if question:
            total += 1
            if user_answer == question['correct_answer']:
                score += 1
    
    percentage = round((score / total * 100), 1) if total > 0 else 0
    
    print(f"📊 Quiz {doc_id}: {score}/{total} correct ({percentage}%)")
    
    return jsonify({
        'score': score,
        'total': total,
        'percentage': percentage
    })

@app.route('/logout')
def logout():
    flash('👋 Thanks for using Quiz Universe!', 'success')
    return redirect(url_for('index'))

if __name__ == '__main__':
    print("🌌 Quiz Universe - REAL PDF Scanning + Random Answers!")
    print("📱 Go to: http://127.0.0.1:5000")
    print("🚀 Features: PDF upload → Text extraction → Random questions → Score!")
    app.run(debug=True, host='127.0.0.1', port=5000)
