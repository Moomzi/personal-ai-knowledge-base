# app.py
from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import requests
import json
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

app = Flask(__name__)

# 配置SQLite数据库
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# 配置DeepSeek API
DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', '你的API密钥')
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

# ========== 数据库模型 ==========
class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default="未分类")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'category': self.category,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M')
        }

class Idea(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.Text, nullable=False)
    tags = db.Column(db.String(200))
    image_url = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ========== 路由定义 ==========
@app.route('/')
def index():
    """主页 - 展示所有笔记"""
    notes = Note.query.order_by(Note.created_at.desc()).all()
    return render_template('index.html', notes=notes)

@app.route('/add', methods=['GET', 'POST'])
def add_note():
    """添加新笔记"""
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        category = request.form['category']
        
        new_note = Note(title=title, content=content, category=category)
        db.session.add(new_note)
        db.session.commit()
        
        return redirect(url_for('index'))
    
    return render_template('add.html')

@app.route('/ai', methods=['GET', 'POST'])
def ai_assistant():
    """AI助手页面"""
    if request.method == 'POST':
        user_message = request.json.get('message', '')
        
        # 获取数据库中的笔记作为上下文
        notes = Note.query.all()
        context = "\n".join([f"- {note.title}: {note.content[:100]}..." for note in notes[:5]])
        
        # 构建提示词
        prompt = f"""你是一个基于个人知识库的AI助手。

用户的个人数据库内容（最近5条笔记）：
{context}

用户问题：{user_message}

请基于以上数据库内容回答用户问题，如果信息不足，可以合理推测或询问更多细节。
回答要友好、有帮助，体现个性化关怀。
"""
        
        # 调用DeepSeek API
        headers = {
            'Authorization': f'Bearer {DEEPSEEK_API_KEY}',
            'Content-Type': 'application/json'
        }
        
        data = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": "你是一个基于用户个人数据库的AI助手。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7
        }
        
        try:
            response = requests.post(DEEPSEEK_API_URL, headers=headers, json=data)
            if response.status_code == 200:
                ai_response = response.json()['choices'][0]['message']['content']
                return jsonify({'response': ai_response})
            else:
                return jsonify({'error': 'API调用失败'}), 500
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    return render_template('ai.html')

# ========== API接口 ==========
@app.route('/api/notes')
def get_notes():
    """获取所有笔记的API接口"""
    notes = Note.query.all()
    return jsonify([note.to_dict() for note in notes])

@app.route('/api/notes/<int:id>')
def get_note(id):
    """获取单条笔记"""
    note = Note.query.get_or_404(id)
    return jsonify(note.to_dict())

# ========== 初始化数据库 ==========
with app.app_context():
    db.create_all()
    
    # 添加一些示例数据（首次运行时）
    if Note.query.count() == 0:
        sample_notes = [
            Note(title="设计学习计划", content="每周学习色彩理论、排版原则、用户研究", category="学习"),
            Note(title="项目灵感", content="设计一个环保主题的APP，强调自然色彩和简洁界面", category="灵感"),
            Note(title="Python学习笔记", content="Flask框架很适合快速搭建Web应用", category="技术")
        ]
        db.session.add_all(sample_notes)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True, port=5001)
