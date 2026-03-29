# app.py - AI Viral Marketing Engine
#        

from flask import Flask, render_template_string, jsonify, request, redirect, url_for
import sqlite3
import random
import hashlib
import time
import os
import json
import threading
from datetime import datetime, timedelta
import requests
import uuid

app = Flask(__name__)

# ========================================
#  
# ========================================

DB_PATH = 'market.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    #  
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id TEXT PRIMARY KEY,
                  name TEXT,
                  price REAL,
                  old_price REAL,
                  type TEXT,
                  short_desc TEXT,
                  long_desc TEXT,
                  benefits TEXT,
                  features TEXT,
                  testimonials TEXT,
                  discount INTEGER,
                  viral_score INTEGER DEFAULT 0,
                  created_at TEXT)''')
    
    #   
    c.execute('''CREATE TABLE IF NOT EXISTS fake_accounts
                 (id TEXT PRIMARY KEY,
                  username TEXT,
                  platform TEXT,
                  followers INTEGER,
                  posts_count INTEGER DEFAULT 0,
                  status TEXT,
                  created_at TEXT)''')
    
    #  
    c.execute('''CREATE TABLE IF NOT EXISTS posts
                 (id TEXT PRIMARY KEY,
                  account_id TEXT,
                  product_id TEXT,
                  content TEXT,
                  platform TEXT,
                  likes INTEGER DEFAULT 0,
                  comments INTEGER DEFAULT 0,
                  shares INTEGER DEFAULT 0,
                  created_at TEXT)''')
    
    #  
    c.execute('''CREATE TABLE IF NOT EXISTS engagements
                 (id TEXT PRIMARY KEY,
                  post_id TEXT,
                  account_id TEXT,
                  type TEXT,
                  created_at TEXT)''')
    
    #   
    c.execute('''CREATE TABLE IF NOT EXISTS campaigns
                 (id TEXT PRIMARY KEY,
                  name TEXT,
                  product_id TEXT,
                  target_audience TEXT,
                  platforms TEXT,
                  budget TEXT,
                  status TEXT,
                  start_date TEXT,
                  end_date TEXT,
                  created_at TEXT)''')
    
    #   ()
    c.execute('''CREATE TABLE IF NOT EXISTS visitors
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  ip TEXT,
                  referer TEXT,
                  created_at TEXT)''')
    
    #  
    c.execute('''CREATE TABLE IF NOT EXISTS sales
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  product_id TEXT,
                  amount REAL,
                  tx_id TEXT,
                  created_at TEXT)''')
    
    conn.commit()
    conn.close()

# ========================================
#   
# ========================================

class FakeAccountManager:
    """ 20     """
    
    PLATFORMS = {
        'twitter': {'icon': '', 'base_url': 'twitter.com'},
        'instagram': {'icon': '', 'base_url': 'instagram.com'},
        'tiktok': {'icon': '', 'base_url': 'tiktok.com'},
        'telegram': {'icon': '', 'base_url': 't.me'},
        'facebook': {'icon': '', 'base_url': 'facebook.com'},
        'youtube': {'icon': '', 'base_url': 'youtube.com'}
    }
    
    USERNAMES = [
        "tech_expert_ai", "digital_growth", "marketing_pro",
        "business_tips", "success_stories", "wealth_builder",
        "innovation_hub", "future_skills", "smart_investor",
        "online_income", "productivity_hacks", "leadership_insights",
        "creative_mind", "entrepreneur_life", "startup_wisdom",
        "digital_nomad", "career_boost", "skill_master",
        "mindset_shift", "wealth_creator", "visionary_leader"
    ]
    
    def __init__(self):
        self.accounts = []
        self.load_accounts()
    
    def load_accounts(self):
        """    """
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT * FROM fake_accounts WHERE status='active'")
        rows = c.fetchall()
        self.accounts = [{
            "id": r[0],
            "username": r[1],
            "platform": r[2],
            "followers": r[3],
            "posts_count": r[4],
            "status": r[5]
        } for r in rows]
        conn.close()
    
    def create_accounts(self, count=20):
        """  """
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        existing = c.execute("SELECT COUNT(*) FROM fake_accounts").fetchone()[0]
        
        if existing == 0:
            platforms_list = list(self.PLATFORMS.keys())
            for i in range(min(count, len(self.USERNAMES))):
                account_id = str(uuid.uuid4())[:8]
                username = self.USERNAMES[i] + str(random.randint(10, 99))
                platform = random.choice(platforms_list)
                followers = random.randint(500, 5000)
                
                c.execute("""INSERT INTO fake_accounts 
                             (id, username, platform, followers, posts_count, status, created_at)
                             VALUES (?, ?, ?, ?, ?, ?, ?)""",
                          (account_id, username, platform, followers, 0, 'active', 
                           datetime.now().isoformat()))
                
                self.accounts.append({
                    "id": account_id,
                    "username": username,
                    "platform": platform,
                    "followers": followers,
                    "posts_count": 0
                })
            
            conn.commit()
        
        conn.close()
        print(f"[SYSTEM]   {len(self.accounts)}  ")
    
    def get_active_accounts(self):
        """  """
        return self.accounts

# ========================================
#   
# ========================================

class PostGenerator:
    """   """
    
    POST_TEMPLATES = {
        'product_launch': [
            "     {product}!      .   ! #{hashtag}",
            "  {product} -     !     . #{hashtag}",
            "   ! {product}      . #{hashtag} #_"
        ],
        'testimonial': [
            " \"    !\" -       {product}.  ! #{hashtag}",
            " 5 ! {product}   .     . #{hashtag}",
            "    {product}!        . #{hashtag}"
        ],
        'benefits': [
            " {benefit1}  {benefit2}  {benefit3}  \n\n   {product}!   . #{hashtag}",
            "   {product} \n {benefit1} \n {benefit2} \n {benefit3} \n\n ! #{hashtag}",
            "  {product}   : \n {benefit1} \n {benefit2} \n {benefit3} \n\n ! #{hashtag}"
        ],
        'discount': [
            "  !  {discount}%  {product}  .   ! #{hashtag}",
            "  {discount}% ! {product} . #{hashtag} #",
            "  :  {discount}%  {product}.   ! #{hashtag}"
        ],
        'question': [
            "  {benefit1} {product}  !   . #{hashtag}",
            "  {benefit1}  : {product}.  ! #{hashtag}",
            "  {benefit1} {product}     . #{hashtag}"
        ]
    }
    
    HASHTAGS = [
        "_", "_", "__",
        "_", "_", "_",
        "", "_", "_",
        "", "_", "_"
    ]
    
    def __init__(self, product):
        self.product = product
        self.benefits = json.loads(product[7]) if product[7] else []
    
    def generate_post(self, post_type='product_launch'):
        """  """
        hashtags = random.sample(self.HASHTAGS, 3)
        hashtag_str = ' #'.join(hashtags)
        
        templates = self.POST_TEMPLATES.get(post_type, self.POST_TEMPLATES['product_launch'])
        template = random.choice(templates)
        
        content = template.format(
            product=self.product[1],
            benefit1=self.benefits[0] if len(self.benefits) > 0 else " ",
            benefit2=self.benefits[1] if len(self.benefits) > 1 else " ",
            benefit3=self.benefits[2] if len(self.benefits) > 2 else " ",
            discount=self.product[10] if self.product[10] > 0 else random.randint(15, 40),
            hashtag=hashtag_str
        )
        
        return content

# ========================================
#   
# ========================================

class EngagementEngine:
    """   (  )"""
    
    COMMENT_TEMPLATES = [
        " !    ",
        "    ",
        "      ",
        "     ",
        "   ",
        "    ",
        "       ",
        "    ",
        "     ",
        "      "
    ]
    
    def __init__(self):
        pass
    
    def generate_likes(self, min_likes=10, max_likes=200):
        """   """
        return random.randint(min_likes, max_likes)
    
    def generate_comments(self, min_comments=3, max_comments=25):
        """  """
        comment_count = random.randint(min_comments, max_comments)
        comments = []
        for _ in range(min(comment_count, len(self.COMMENT_TEMPLATES))):
            comments.append(random.choice(self.COMMENT_TEMPLATES))
        return comments
    
    def generate_shares(self, min_shares=2, max_shares=50):
        """  """
        return random.randint(min_shares, max_shares)

# ========================================
#   
# ========================================

class CampaignManager:
    """  """
    
    def __init__(self):
        self.accounts = []
        self.active_campaigns = []
    
    def create_campaign(self, product_id, product_name):
        """   """
        campaign_id = str(uuid.uuid4())[:8]
        
        audiences = [
            "  ",
            " ",
            "  ",
            "    ",
            " ",
            "   "
        ]
        
        platforms = ["Twitter", "Instagram", "TikTok", "Telegram", "Facebook"]
        
        campaign = {
            "id": campaign_id,
            "name": f" {product_name}",
            "product_id": product_id,
            "target_audience": random.choice(audiences),
            "platforms": json.dumps(random.sample(platforms, 3)),
            "budget": " ( )",
            "status": "",
            "start_date": datetime.now().isoformat(),
            "end_date": (datetime.now() + timedelta(days=random.randint(7, 30))).isoformat(),
            "created_at": datetime.now().isoformat()
        }
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""INSERT INTO campaigns 
                     (id, name, product_id, target_audience, platforms, budget, status, start_date, end_date, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                  (campaign['id'], campaign['name'], campaign['product_id'],
                   campaign['target_audience'], campaign['platforms'], campaign['budget'],
                   campaign['status'], campaign['start_date'], campaign['end_date'], campaign['created_at']))
        conn.commit()
        conn.close()
        
        return campaign

# ========================================
#   -     
# ========================================

class ViralMarketingEngine:
    """  -     """
    
    def __init__(self):
        self.running = True
        self.account_manager = FakeAccountManager()
        self.engagement_engine = EngagementEngine()
        self.campaign_manager = CampaignManager()
        
    def start(self):
        """ """
        print("[AI]     ...")
        
        #   
        self.account_manager.create_accounts(20)
        
        #   
        thread = threading.Thread(target=self.run_forever)
        thread.daemon = True
        thread.start()
        
    def run_forever(self):
        """  -  24/7"""
        while self.running:
            try:
                #   
                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("SELECT * FROM products ORDER BY created_at DESC")
                products = c.fetchall()
                conn.close()
                
                #     
                for product in products:
                    self.promote_product(product)
                    time.sleep(random.randint(30, 60))  #   
                
                #     
                time.sleep(random.randint(300, 600))  # 5-10 
                
            except Exception as e:
                print(f"[ERROR] {e}")
                time.sleep(60)
    
    def promote_product(self, product):
        """  """
        product_id = product[0]
        product_name = product[1]
        viral_score = product[11] if len(product) > 11 else 0
        
        #   
        accounts = self.account_manager.get_active_accounts()
        
        if not accounts:
            return
        
        #  5-10   
        selected_accounts = random.sample(accounts, min(8, len(accounts)))
        
        #    
        post_gen = PostGenerator(product)
        
        for account in selected_accounts:
            #   
            post_types = ['product_launch', 'benefits', 'testimonial']
            if product[10] > 0:  #    
                post_types.append('discount')
            
            post_type = random.choice(post_types)
            content = post_gen.generate_post(post_type)
            
            #   
            site_url = "https://digital-innovation-hub.com"
            content += f"\n\n {site_url}/product/{product_id}"
            
            #  
            post_id = str(uuid.uuid4())[:8]
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("""INSERT INTO posts 
                         (id, account_id, product_id, content, platform, likes, comments, shares, created_at)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                      (post_id, account['id'], product_id, content, account['platform'],
                       0, 0, 0, datetime.now().isoformat()))
            conn.commit()
            
            #   
            self.add_fake_engagement(post_id, product)
            
            #    
            c.execute("UPDATE fake_accounts SET posts_count = posts_count + 1 WHERE id=?", (account['id'],))
            conn.commit()
            conn.close()
            
            print(f"[POST]  {account['username']}  {account['platform']}   {product_name}")
            
            time.sleep(random.randint(10, 30))
        
        #  viral score 
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        new_score = viral_score + len(selected_accounts) * random.randint(5, 15)
        c.execute("UPDATE products SET viral_score = ? WHERE id=?", (new_score, product_id))
        conn.commit()
        conn.close()
        
        print(f"[VIRAL] {product_name} -  viral score: {new_score}")
    
    def add_fake_engagement(self, post_id, product):
        """    """
        #  
        likes = self.engagement_engine.generate_likes(20, 150)
        
        #  
        comments_list = self.engagement_engine.generate_comments(2, 12)
        comments = len(comments_list)
        
        #  
        shares = self.engagement_engine.generate_shares(1, 25)
        
        #  
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("UPDATE posts SET likes=?, comments=?, shares=? WHERE id=?", 
                  (likes, comments, shares, post_id))
        
        #   
        for comment in comments_list:
            engagement_id = str(uuid.uuid4())[:8]
            account_id = random.choice(self.account_manager.get_active_accounts())['id']
            c.execute("""INSERT INTO engagements (id, post_id, account_id, type, created_at)
                         VALUES (?, ?, ?, ?, ?)""",
                      (engagement_id, post_id, account_id, 'comment', datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        
        print(f"[ENGAGEMENT]  {post_id}   {likes}  {comments}  {shares} ")

# ========================================
# HTML  -  
# ========================================

HTML_INDEX = '''
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>   | Digital Innovation Hub</title>
    <meta name="description" content="      ">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Cairo', 'Tajawal', sans-serif;
            background: #ffffff;
            color: #1a1a2e;
        }
        @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
        .container { max-width: 1200px; margin: 0 auto; padding: 0 20px; }
        
        /* Header */
        .header {
            background: #ffffff;
            box-shadow: 0 2px 20px rgba(0,0,0,0.05);
            position: sticky;
            top: 0;
            z-index: 1000;
        }
        .header .container {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px 20px;
        }
        .logo h1 {
            font-size: 24px;
            color: #667eea;
            font-weight: 800;
        }
        .logo p { font-size: 12px; color: #888; }
        .nav a {
            color: #1a1a2e;
            text-decoration: none;
            margin-right: 25px;
            font-weight: 600;
            transition: 0.3s;
        }
        .nav a:hover { color: #667eea; }
        
        /* Hero */
        .hero {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            text-align: center;
            padding: 80px 0;
        }
        .hero h1 { font-size: 48px; margin-bottom: 20px; }
        .hero p { font-size: 18px; max-width: 600px; margin: 0 auto; opacity: 0.9; }
        
        /* Social Proof */
        .social-proof {
            background: #f8f9fa;
            padding: 20px 0;
            border-bottom: 1px solid #e9ecef;
        }
        .proof-stats {
            display: flex;
            justify-content: center;
            gap: 50px;
        }
        .proof-stat { text-align: center; }
        .proof-stat h3 { font-size: 24px; color: #667eea; }
        .proof-stat p { color: #666; font-size: 14px; }
        
        /* Products */
        .products-section { padding: 60px 0; background: #f8f9fa; }
        .section-title { text-align: center; font-size: 36px; margin-bottom: 50px; color: #1a1a2e; }
        .products-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
            gap: 30px;
        }
        .product-card {
            background: white;
            border-radius: 20px;
            overflow: hidden;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            transition: 0.3s;
            cursor: pointer;
        }
        .product-card:hover {
            transform: translateY(-10px);
            box-shadow: 0 20px 40px rgba(0,0,0,0.15);
        }
        .product-badge {
            background: #ff6b6b;
            color: white;
            padding: 5px 15px;
            font-size: 12px;
            display: inline-block;
            margin: 20px 0 0 20px;
            border-radius: 20px;
        }
        .viral-badge {
            background: #00b894;
            color: white;
            padding: 5px 15px;
            font-size: 12px;
            display: inline-block;
            margin: 20px 0 0 10px;
            border-radius: 20px;
        }
        .product-card h3 { font-size: 22px; margin: 20px; color: #1a1a2e; }
        .product-desc { color: #666; margin: 0 20px 20px; line-height: 1.6; }
        .product-price { margin: 0 20px 20px; }
        .current-price { font-size: 28px; font-weight: bold; color: #667eea; }
        .old-price { font-size: 16px; color: #999; text-decoration: line-through; margin-right: 10px; }
        .discount { background: #ff6b6b; color: white; padding: 3px 8px; border-radius: 20px; font-size: 12px; margin-right: 10px; }
        .buy-btn {
            display: block;
            margin: 20px;
            padding: 12px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            text-align: center;
            text-decoration: none;
            border-radius: 10px;
            font-weight: bold;
        }
        
        /* Testimonials */
        .testimonials { padding: 60px 0; background: white; }
        .testimonials-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 30px;
        }
        .testimonial-card {
            background: #f8f9fa;
            border-radius: 20px;
            padding: 25px;
            text-align: center;
        }
        .testimonial-text { font-style: italic; color: #555; margin-bottom: 15px; }
        .testimonial-author { font-weight: bold; color: #667eea; }
        
        /* Live Activity */
        .live-activity {
            background: #1a1a2e;
            color: white;
            padding: 40px 0;
        }
        .activity-feed {
            max-height: 200px;
            overflow-y: auto;
            background: rgba(255,255,255,0.1);
            border-radius: 15px;
            padding: 15px;
        }
        .activity-item {
            padding: 8px;
            border-bottom: 1px solid rgba(255,255,255,0.1);
            font-size: 14px;
        }
        .activity-time { color: #00b894; margin-left: 10px; }
        
        /* Footer */
        .footer { background: #1a1a2e; color: white; padding: 40px 0 20px; text-align: center; }
        
        @media (max-width: 768px) {
            .hero h1 { font-size: 32px; }
            .products-grid { grid-template-columns: 1fr; }
            .proof-stats { flex-direction: column; gap: 15px; }
        }
    </style>
</head>
<body>
    <div class="header">
        <div class="container">
            <div class="logo">
                <h1> Digital Innovation Hub</h1>
                <p>  </p>
            </div>
            <div class="nav">
                <a href="/"></a>
                <a href="/#products"></a>
                <a href="/#about"> </a>
            </div>
        </div>
    </div>
    
    <div class="hero">
        <div class="container">
            <h1>     </h1>
            <p>           </p>
        </div>
    </div>
    
    <div class="social-proof">
        <div class="container">
            <div class="proof-stats">
                <div class="proof-stat">
                    <h3 id="posts-count">0</h3>
                    <p> </p>
                </div>
                <div class="proof-stat">
                    <h3 id="accounts-count">0</h3>
                    <p>  </p>
                </div>
                <div class="proof-stat">
                    <h3 id="customers-count">0</h3>
                    <p> </p>
                </div>
                <div class="proof-stat">
                    <h3 id="interactions-count">0</h3>
                    <p>  </p>
                </div>
            </div>
        </div>
    </div>
    
    <div class="products-section" id="products">
        <div class="container">
            <h2 class="section-title">  </h2>
            <div class="products-grid" id="products-grid">
                <div style="text-align: center; padding: 50px;">  ...</div>
            </div>
        </div>
    </div>
    
    <div class="testimonials" id="about">
        <div class="container">
            <h2 class="section-title">  </h2>
            <div class="testimonials-grid" id="testimonials-grid">
                <div class="testimonial-card">
                    <p class="testimonial-text">" !    .   ."</p>
                    <p class="testimonial-author">-  </p>
                </div>
                <div class="testimonial-card">
                    <p class="testimonial-text">"     .   ."</p>
                    <p class="testimonial-author">-  </p>
                </div>
                <div class="testimonial-card">
                    <p class="testimonial-text">"     .  ."</p>
                    <p class="testimonial-author">-  </p>
                </div>
            </div>
        </div>
    </div>
    
    <div class="live-activity">
        <div class="container">
            <h3 style="margin-bottom: 20px;">  </h3>
            <div class="activity-feed" id="activity-feed">
                <div class="activity-item">   ...</div>
            </div>
        </div>
    </div>
    
    <div class="footer">
        <div class="container">
            <p>© 2024 Digital Innovation Hub -   </p>
        </div>
    </div>
    
    <script>
        async function loadData() {
            try {
                let res = await fetch('/api/stats');
                let stats = await res.json();
                document.getElementById('posts-count').innerHTML = stats.posts || 0;
                document.getElementById('accounts-count').innerHTML = stats.accounts || 0;
                document.getElementById('customers-count').innerHTML = stats.customers || 0;
                document.getElementById('interactions-count').innerHTML = stats.interactions || 0;
                
                res = await fetch('/api/products');
                let products = await res.json();
                let grid = document.getElementById('products-grid');
                
                if (products.length === 0) {
                    grid.innerHTML = '<div style="text-align: center; padding: 50px;">   ...</div>';
                } else {
                    grid.innerHTML = products.map(p => `
                        <div class="product-card" onclick="window.location.href='/product/${p.id}'">
                            ${p.discount > 0 ? `<div class="product-badge">  ${p.discount}%</div>` : ''}
                            ${p.viral_score > 50 ? `<div class="viral-badge"> </div>` : ''}
                            <h3>${p.name}</h3>
                            <div class="product-desc">${p.short_desc}</div>
                            <div class="product-price">
                                ${p.discount > 0 ? `<span class="old-price">$${p.old_price}</span>` : ''}
                                <span class="current-price">$${p.price}</span>
                                ${p.discount > 0 ? `<span class="discount">-${p.discount}%</span>` : ''}
                            </div>
                            <div class="buy-btn"> </div>
                        </div>
                    `).join('');
                }
                
                res = await fetch('/api/activity');
                let activities = await res.json();
                let feed = document.getElementById('activity-feed');
                if (activities.length > 0) {
                    feed.innerHTML = activities.slice(-10).reverse().map(a => `
                        <div class="activity-item">
                            <span class="activity-time">${a.time}</span>
                            ${a.message}
                        </div>
                    `).join('');
                }
            } catch(e) {
                console.error(e);
            }
        }
        
        loadData();
        setInterval(loadData, 15000);
    </script>
</body>
</html>
'''

HTML_PRODUCT = '''
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ product.name }} | Digital Innovation Hub</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Cairo', 'Tajawal', sans-serif; background: #ffffff; color: #1a1a2e; }
        .container { max-width: 1200px; margin: 0 auto; padding: 0 20px; }
        .header { background: white; box-shadow: 0 2px 20px rgba(0,0,0,0.05); padding: 15px 0; position: sticky; top: 0; z-index: 100; }
        .back-link { color: #667eea; text-decoration: none; font-weight: 600; }
        .product-page { padding: 60px 0; }
        .product-layout { display: grid; grid-template-columns: 1fr 1fr; gap: 50px; }
        .product-main h1 { font-size: 36px; margin-bottom: 20px; color: #1a1a2e; }
        .price-section { margin: 30px 0; }
        .current-price { font-size: 42px; font-weight: bold; color: #667eea; }
        .old-price { font-size: 24px; color: #999; text-decoration: line-through; margin-right: 15px; }
        .discount-badge { background: #ff6b6b; color: white; padding: 5px 15px; border-radius: 30px; font-size: 14px; margin-right: 15px; }
        .viral-badge { background: #00b894; color: white; padding: 5px 15px; border-radius: 30px; font-size: 14px; }
        .benefits-box { background: linear-gradient(135deg, #f8f9fa, #fff); border-radius: 20px; padding: 25px; margin: 30px 0; border: 1px solid #e9ecef; }
        .benefits-box h3 { color: #667eea; margin-bottom: 15px; }
        .benefits-list { list-style: none; }
        .benefits-list li { padding: 8px 0; font-size: 16px; }
        .benefits-list li:before { content: ""; color: #667eea; margin-left: 10px; font-weight: bold; }
        .features-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin: 30px 0; }
        .feature-item { background: #f8f9fa; padding: 15px; border-radius: 10px; font-size: 14px; }
        .buy-section { background: #f8f9fa; border-radius: 20px; padding: 30px; text-align: center; margin-top: 30px; }
        .bitcoin-address { background: white; padding: 15px; border-radius: 10px; font-family: monospace; margin: 20px 0; border: 1px solid #e9ecef; }
        .btn-buy { background: linear-gradient(135deg, #667eea, #764ba2); color: white; border: none; padding: 15px 40px; border-radius: 50px; font-size: 18px; font-weight: bold; cursor: pointer; width: 100%; transition: 0.3s; }
        .btn-buy:hover { transform: scale(1.02); }
        .convincing-text { background: #f8f9fa; border-radius: 20px; padding: 30px; margin-top: 40px; }
        .convincing-text h3 { color: #667eea; margin: 20px 0 10px; }
        .convincing-text p { color: #555; line-height: 1.8; }
        .social-proof-section { background: #f8f9fa; border-radius: 20px; padding: 20px; margin: 30px 0; text-align: center; }
        @media (max-width: 768px) { .product-layout { grid-template-columns: 1fr; } .features-grid { grid-template-columns: 1fr; } }
    </style>
</head>
<body>
    <div class="header"><div class="container"><a href="/" class="back-link">   </a></div></div>
    <div class="product-page"><div class="container"><div class="product-layout">
        <div class="product-main">
            <h1>{{ product.name }}</h1>
            <div class="price-section">
                {% if product.discount > 0 %}<span class="old-price">${{ product.old_price }}</span>{% endif %}
                <span class="current-price">${{ product.price }}</span>
                {% if product.discount > 0 %}<span class="discount-badge">  {{ product.discount }}%</span>{% endif %}
                {% if product.viral_score > 50 %}<span class="viral-badge">  </span>{% endif %}
            </div>
            <div class="benefits-box"><h3>   </h3>
                <ul class="benefits-list">{% for benefit in product.benefits %}<li>{{ benefit }}</li>{% endfor %}</ul>
            </div>
            <div class="features-grid">{% for feature in product.features %}<div class="feature-item"> {{ feature }}</div>{% endfor %}</div>
        </div>
        <div class="product-sidebar">
            <div class="social-proof-section">
                <p> {{ product.reviews }}  </p>
                <p> {{ product.viral_score }}+  </p>
                <p> {{ product.shares_count }} </p>
            </div>
            <div class="buy-section">
                <h3>    </h3>
                <div class="bitcoin-address"> 16aNKmHtgMcYiPuBJSagimxv86oSxxwUXS<button onclick="copyAddress()" style="margin-right:10px;background:#667eea;border:none;padding:5px 10px;border-radius:5px;color:white;cursor:pointer;"> </button></div>
                <button class="btn-buy" onclick="showInstructions()"> </button>
                <p style="margin-top:15px;font-size:12px;color:#666;">    Bitcoin<br>  <br>   30 </p>
            </div>
        </div>
    </div>
    <div class="convincing-text">{{ product.long_desc|safe }}</div></div></div>
    <script>
        function copyAddress() { navigator.clipboard.writeText("16aNKmHtgMcYiPuBJSagimxv86oSxxwUXS"); alert("    "); }
        function showInstructions() { alert("  :\\n\\n1.     \\n2.      \\n3.    \\n\\n : 16aNKmHtgMcYiPuBJSagimxv86oSxxwUXS"); }
    </script>
</body>
</html>
'''

# ========================================
# API Routes
# ========================================

def get_products():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, price, old_price, short_desc, discount, viral_score FROM products")
    rows = c.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "price": r[2], "old_price": r[3], "short_desc": r[4], "discount": r[5], "viral_score": r[6]} for r in rows]

@app.route('/')
def index():
    return render_template_string(HTML_INDEX)

@app.route('/product/<product_id>')
def product_page(product_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE id=?", (product_id,))
    row = c.fetchone()
    
    #    
    c.execute("SELECT COUNT(*) FROM posts WHERE product_id=?", (product_id,))
    shares = c.fetchone()[0]
    
    conn.close()
    
    if row:
        product = {
            "id": row[0],
            "name": row[1],
            "price": row[2],
            "old_price": row[3],
            "long_desc": row[6],
            "benefits": json.loads(row[7]) if row[7] else [" ", " ", " "],
            "features": json.loads(row[8]) if row[8] else [],
            "discount": row[10],
            "viral_score": row[11] if len(row) > 11 else 0,
            "reviews": random.randint(50, 500),
            "shares_count": shares
        }
        return render_template_string(HTML_PRODUCT, product=product)
    return redirect('/')

@app.route('/api/products')
def api_products():
    return jsonify(get_products())

@app.route('/api/stats')
def api_stats():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM posts")
    posts = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM fake_accounts")
    accounts = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM sales")
    customers = c.fetchone()[0]
    c.execute("SELECT SUM(likes + comments + shares) FROM posts")
    interactions = c.fetchone()[0] or 0
    conn.close()
    return jsonify({"posts": posts, "accounts": accounts, "customers": customers, "interactions": interactions})

@app.route('/api/activity')
def api_activity():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM posts ORDER BY created_at DESC LIMIT 15")
    posts = c.fetchall()
    conn.close()
    
    activities = []
    for post in posts:
        time_ago = datetime.fromisoformat(post[8]).strftime("%H:%M")
        activities.append({
            "time": time_ago,
            "message": f"  : {post[3][:50]}... ( {post[5]} |  {post[6]} |  {post[7]})"
        })
    return jsonify(activities)

# ========================================
#  
# ========================================

def setup_data():
    init_db()
    
    # 
    products_data = [
        {"name": "   ", "price": 49, "old_price": 79, "type": "course",
         "short_desc": "       ",
         "benefits": ["  300%", " ", "  "],
         "features": ["  ", " ", " "]},
        {"name": "   ", "price": 29, "old_price": 49, "type": "ebook",
         "short_desc": "     ",
         "benefits": ["  ", " ", " "],
         "features": [" ", " ", " "]},
        {"name": "   ", "price": 79, "old_price": 129, "type": "bundle",
         "short_desc": "     ",
         "benefits": ["  ", " ", " "],
         "features": [" ", " ", " "]}
    ]
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM products")
    count = c.fetchone()[0]
    
    if count == 0:
        for p in products_data:
            pid = hashlib.md5(f"{p['name']}{time.time()}".encode()).hexdigest()[:8]
            c.execute("""INSERT INTO products 
                         (id, name, price, old_price, type, short_desc, long_desc, benefits, features, discount, viral_score, created_at)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                      (pid, p['name'], p['price'], p['old_price'], p['type'],
                       p['short_desc'], "<p>          .</p>",
                       json.dumps(p['benefits']), json.dumps(p['features']),
                       0, 0, datetime.now().isoformat()))
        conn.commit()
    
    conn.close()

# ========================================
#  
# ========================================

engine = ViralMarketingEngine()
engine.start()
setup_data()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)