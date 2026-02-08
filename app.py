from flask import Flask, render_template, request, redirect, session
from flask_sqlalchemy import SQLAlchemy
from flask_apscheduler import APScheduler
from datetime import datetime, timedelta
import urllib.parse
import os

# ---------------- PATH SETUP ----------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')
os.makedirs(INSTANCE_DIR, exist_ok=True)

# ---------------- APP SETUP ----------------
app = Flask(__name__)
app.secret_key = "gym_secret_key"

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(INSTANCE_DIR, 'database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ---------------- SCHEDULER ----------------
scheduler = APScheduler()
scheduler.init_app(app)
scheduler.start()

# ---------------- PLAN DAYS ----------------
PLAN_DAYS = {
    "1_month": 31,
    "3_month": 93,
    "6_month": 186,
    "1_year": 365
}

# ---------------- DATABASE ----------------
# ---------------- DATABASE ----------------
class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # --- Auth & Personal ---
    username = db.Column(db.String(100), unique=True, nullable=True) # key for login
    password = db.Column(db.String(100), nullable=True) # simple text for this scope
    name = db.Column(db.String(100))
    phone = db.Column(db.String(15))
    age = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(10), nullable=True)
    height = db.Column(db.Float, nullable=True) # cm
    weight = db.Column(db.Float, nullable=True) # kg
    goal = db.Column(db.String(50), nullable=True) # 'Weight Loss', 'Muscle Gain', etc.
    
    # --- Gym Data ---
    fees = db.Column(db.Integer)
    joining_date = db.Column(db.String(20))
    last_fee_date = db.Column(db.String(20))
    plan = db.Column(db.String(20))
    
    # --- Auto-Generated ---
    diet_chart = db.Column(db.Text, nullable=True)
    workout_chart = db.Column(db.Text, nullable=True)

    # --- Payment System ---
    sms_sent_count = db.Column(db.Integer, default=0)
    last_sms_date = db.Column(db.String(20), nullable=True)
    payment_proof = db.Column(db.String(200))
    payment_done = db.Column(db.Boolean, default=False)
    payment_status = db.Column(db.String(20), default="Unpaid") # Unpaid, Pending, Paid

with app.app_context():
    db.create_all()

# ---------------- CHART GENERATION LOGIC ----------------
def generate_charts(goal, weight, height, age, gender):
    """
    Generates detailed HTML tables for Diet and Workout plans.
    """
    diet_html = ""
    workout_html = ""
    
    # --- STYLING UTILS ---
    table_start = '<div class="table-container"><table><thead><tr><th>Time/Meal</th><th>Food Items</th><th>Macros/Notes</th></tr></thead><tbody>'
    table_end = '</tbody></table></div>'
    
    workout_table_start = '<div class="table-container"><table><thead><tr><th>Exercise</th><th>Sets x Reps</th><th>Target Muscle</th></tr></thead><tbody>'
    
    # --- DIET PLANS ---
    if "Loss" in goal:
        rows = [
            ("Breakfast (8:00 AM)", "Oatmeal (50g) + Water/Skim Milk + 5 Almonds + 1 Scoop Whey (Optional)", "High Fiber, Moderate Protein"),
            ("Snack (11:00 AM)", "Green Tea + 1 Apple", "Antioxidants, Metabolism Boost"),
            ("Lunch (2:00 PM)", "Grilled Chicken Breast (150g) + Salad (Cucumber/Tomato) + 1 Roti", "High Protein, Low Carb"),
            ("Pre-Workout (5:00 PM)", "Black Coffee (No Sugar)", "Caffeine for Energy"),
            ("Post-Workout (7:00 PM)", "Boiled Egg Whites (6) OR 1 Scoop Whey Isolate", "Immediate Reference"),
            ("Dinner (9:00 PM)", "Lentil Soup (Dal) + Steamed Veggies (Broccoli/Beans)", "Light, Easy Digestion")
        ]
    elif "Muscle" in goal or "Gain" in goal:
        rows = [
            ("Breakfast (8:00 AM)", "4 Eggs (2 Whole) + 2 Toast + Banana Shake (Milk + Peanut Butter)", "High Calorie, High Protein"),
            ("Snack (11:00 AM)", "Handful of Mixed Nuts + Greek Yogurt", "Healthy Fats"),
            ("Lunch (2:00 PM)", "Rice (1 Bowl) + Chicken Curry / Paneer Bhurji + Dal + Curd", "Carb Heavy for Energy"),
            ("Pre-Workout (5:00 PM)", "Banana + Toast with Jam + Black Coffee", "Quick Carbs"),
            ("Post-Workout (7:00 PM)", "Whey Protein + Dextrose/Gatorade", "Glycogen Replenishment"),
            ("Dinner (9:00 PM)", "3 Rotis + Fish / Soya Chunks + Green Salad", "Slow Digesting Protein")
        ]
    else: # General Fitness
        rows = [
            ("Breakfast (8:00 AM)", "Poha / Upma with Peanuts & Veggies + 1 Glass Milk", "Balanced Start"),
            ("Snack (11:00 AM)", "Seasonal Fruit (Papaya/Watermelon)", "Vitamins"),
            ("Lunch (2:00 PM)", "2 Roti + Dal + Sabzi + Rice + Salad", "Standard Indian Balanced Meal"),
            ("Snack (5:00 PM)", "Roasted Chana / Popcorn + Tea", "Low Calorie Snack"),
            ("Dinner (8:30 PM)", "Light Roti / Khichdi + Paneer", "Moderate Carbs")
        ]
    
    diet_html = table_start + "".join([f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td></tr>" for r in rows]) + table_end

    # --- WORKOUT PLANS ---
    # Structure: ("Day", [List of (Exercise, Sets, Muscle)])
    if "Loss" in goal:
        plan = [
            ("Day 1: Full Body Circuit", [
                ("Jumping Jacks", "3 x 50 secs", "Cardio"),
                ("Bodyweight Squats", "3 x 20", "Legs"),
                ("Pushups (Incline/Normal)", "3 x 12-15", "Chest/Triceps"),
                ("Plank", "3 x 45 secs", "Core")
            ]),
            ("Day 2: Cardio & Abs", [
                ("Treadmill Run / Brisk Walk", "30 Mins", "Cardio"),
                ("Crunches", "3 x 20", "Abs"),
                ("Leg Raises", "3 x 15", "Lower Abs"),
                ("Russian Twists", "3 x 20", "Obliques")
            ]),
            ("Day 3: Lower Body Focus", [
                ("Lunges", "3 x 12 (Each Leg)", "Quads/Glutes"),
                ("Glute Bridges", "3 x 15", "Glutes"),
                ("Calf Raises", "4 x 20", "Calves")
            ])
        ]
    elif "Muscle" in goal or "Gain" in goal:
         plan = [
            ("Day 1: Chest & Triceps (Push)", [
                ("Bench Press (Flat)", "4 x 8-10", "Chest"),
                ("Incline Dumbbell Press", "3 x 10-12", "Upper Chest"),
                ("Cable Flys", "3 x 15", "Inner Chest"),
                ("Tricep Pushdowns", "3 x 12-15", "Triceps"),
                ("Overhead Extension", "3 x 12", "Triceps Long Head")
            ]),
            ("Day 2: Back & Biceps (Pull)", [
                ("Lat Pulldowns", "4 x 10-12", "Lats"),
                ("Barbell Rows", "3 x 8-10", "Mid Back"),
                ("Face Pulls", "3 x 15", "Rear Delts"),
                ("Barbell Curls", "3 x 10-12", "Biceps"),
                ("Hammer Curls", "3 x 12", "Brachialis")
            ]),
            ("Day 3: Legs & Shoulders", [
                ("Squats", "4 x 8-10", "Quads/Core"),
                ("Leg Press", "3 x 12", "Quads"),
                ("Military Press (Overhead)", "4 x 8-10", "Shoulders"),
                ("Lateral Raises", "3 x 15", "Side Delts")
            ])
        ]
    else: # General
        plan = [
             ("Day 1: Upper Body", [
                ("Pushups", "3 x Max", "Chest/Tri"),
                ("Pullups / Lat Pulldown", "3 x 10", "Back"),
                ("Dumbbell Press", "3 x 12", "Shoulders")
            ]),
            ("Day 2: Lower Body & Core", [
                ("Squats", "3 x 15", "Legs"),
                ("Lunges", "3 x 12", "Legs"),
                ("Plank", "3 x 1 min", "Core")
            ]),
            ("Day 3: Active Recovery", [
                ("Yoga / Stretching", "30 Mins", "Flexibility"),
                ("Brisk Walk", "20 Mins", "Cardio")
            ])
        ]
    
    # Build HTML for Workout
    # We will use headers for Days
    for day_title, exercises in plan:
        workout_html += f"<h4 style='color:var(--primary); margin-top:15px; margin-bottom:5px;'>{day_title}</h4>"
        workout_html += workout_table_start
        for ex in exercises:
            workout_html += f"<tr><td>{ex[0]}</td><td>{ex[1]}</td><td>{ex[2]}</td></tr>"
        workout_html += table_end
        
    return diet_html, workout_html

# ---------------- SMS LINK ----------------
def generate_sms_link(phone, name, fees, plan, days_left, expiry_date):
    payment_page = f"https://prakharsharma123.github.io/Gym_Payment/?amount={fees}"

    message = f"""MAHADEV FITNESS CLUB
Hello {name},

Your gym fees of ₹{fees} are due.
Plan: {plan}
Days left: {days_left}
Expiry Date: {expiry_date}

Pay Online:
{payment_page}

UPI: ashishrajsngh@ybl
— Team Mahadev"""

    return f"sms://{phone}?body={urllib.parse.quote(message)}"

# ---------------- AUTO SMS LOGIC ----------------
def auto_send_sms():
    with app.app_context():
        today = datetime.now().date()
        members = Member.query.filter_by(payment_done=False).all()

        for m in members:
            try:
                # Fallback if date is missing
                if not m.last_fee_date: continue
                
                last_fee = datetime.strptime(m.last_fee_date, "%Y-%m-%d").date()
                plan_days = PLAN_DAYS.get(m.plan, 31)
                expiry = last_fee + timedelta(days=plan_days)
                days_left = (expiry - today).days

                if days_left <= 0:
                    # Only send SMS once per day
                    # Check if last_sms_date is None properly
                    last_sms = m.last_sms_date
                    if last_sms != today.strftime("%Y-%m-%d"):
                        m.sms_sent_count += 1
                        m.last_sms_date = today.strftime("%Y-%m-%d")
                        db.session.commit()

                        sms_link = generate_sms_link(
                            m.phone,
                            m.name,
                            m.fees,
                            m.plan,
                            0,
                            expiry.strftime("%d %b %Y")
                        )

                        print("AUTO SMS:", sms_link)

            except Exception as e:
                print("Error in SMS logic:", e)
                continue

# ---------------- DAILY JOB ----------------
@scheduler.task(
    'cron',
    id='daily_sms_job',
    hour=11,
    minute=0
)
def daily_sms_job():
    auto_send_sms()

# ---------------- LOGIN & LOGOUT ----------------
@app.route("/", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        # 1. ADMIN CHECK
        if username == "Ashish Singh" and password == "Ashish@123":
            session["user"] = "admin"
            session["role"] = "admin"
            return redirect("/admin/dashboard")
        
        # 2. MEMBER CHECK
        member = Member.query.filter_by(username=username, password=password).first()
        if member:
            session["user"] = member.username
            session["role"] = "member"
            session["user_id"] = member.id
            return redirect("/user/dashboard")
        
        error = "Invalid Username or Password"
        
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            # Basic Fields
            name = request.form["name"]
            username = request.form["username"]
            password = request.form["password"]
            phone = request.form["phone"]
            
            # Stats for Charts
            try:
                age = int(request.form.get("age", 25))
                height = float(request.form.get("height", 170))
                weight = float(request.form.get("weight", 70))
            except:
                age, height, weight = 25, 170, 70
                
            gender = request.form.get("gender", "Male")
            goal = request.form.get("goal", "General Fitness")
            
            # Generate Charts
            diet, workout = generate_charts(goal, weight, height, age, gender)
            
            # Create Member (Default status)
            new_member = Member(
                name=name,
                username=username,
                password=password,
                phone=phone,
                age=age,
                height=height,
                weight=weight,
                gender=gender,
                goal=goal,
                diet_chart=diet,
                workout_chart=workout,
                fees=1000, # Default or set by admin later
                plan="1_month",
                joining_date=datetime.now().strftime("%Y-%m-%d"),
                last_fee_date=datetime.now().strftime("%Y-%m-%d") # Mark as new
            )
            
            db.session.add(new_member)
            db.session.commit()
            return redirect("/")
            
        except Exception as e:
            return f"Error: {e}"

    return render_template("register.html")

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin/dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect("/")
    return render_template("dashboard.html", 
                         total_members=Member.query.count(),
                         role="admin")

# ---------------- ADMIN VIEW MEMBER ----------------
@app.route("/admin/view/<int:id>")
def admin_view_member(id):
    if session.get("role") != "admin":
        return redirect("/")
    member = Member.query.get_or_404(id)
    # Reusing user dashboard but passing a flag if needed, 
    # though layout handles it if we check role in template or just hide actions
    return render_template("user_dashboard.html", member=member, admin_view=True)

# ---------------- USER DASHBOARD ----------------
@app.route("/user/dashboard")
def user_dashboard():
    if session.get("role") != "member":
        return redirect("/")
    
    member = Member.query.get(session["user_id"])
    return render_template("user_dashboard.html", member=member)

# ---------------- USER PROFILE UPDATE ----------------
@app.route("/user/profile", methods=["GET", "POST"])
def user_profile():
    if session.get("role") != "member":
        return redirect("/")
        
    member = Member.query.get(session["user_id"])
    
    if request.method == "POST":
        member.age = int(request.form["age"])
        member.weight = float(request.form["weight"])
        member.height = float(request.form["height"])
        member.goal = request.form["goal"]
        
        # Regenerate Charts
        member.diet_chart, member.workout_chart = generate_charts(
            member.goal, member.weight, member.height, member.age, member.gender
        )
        
        db.session.commit()
        return redirect("/user/dashboard")
        
    return render_template("user_profile.html", member=member)

# ---------------- ADD MEMBER (ADMIN) ----------------
@app.route("/add", methods=["GET", "POST"])
def add_member():
    if session.get("role") != "admin":
        return redirect("/")

    if request.method == "POST":
        # Check if updating for Chart generation
        diet, workout = generate_charts(
            "General Fitness", 
            70, 170, 25, "Male" # Defaults for quick add
        )

        member = Member(
            name=request.form["name"],
            phone=request.form["phone"],
            fees=request.form["fees"],
            joining_date=request.form["joining_date"],
            last_fee_date=request.form["last_fee_date"],
            plan=request.form["plan"],
            diet_chart=diet,
            workout_chart=workout
        )
        db.session.add(member)
        db.session.commit()
        return redirect("/members")

    return render_template("add_member.html")

# ---------------- UPLOAD PAYMENT PROOF ----------------
@app.route("/upload_proof/<int:id>", methods=["POST"])
def upload_proof(id):
    # Allow admin OR the user themselves to upload
    if not session.get("user"):
        return redirect("/")

    member = Member.query.get(id)
    file = request.files.get("proof")

    if file and file.filename:
        filename = f"{id}_{file.filename}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        today = datetime.now().strftime("%Y-%m-%d")

        # 🔁 PENDING VERIFICATION
        member.payment_proof = filename
        member.payment_status = "Pending"   # 👈 UI: Verification Pending
        member.payment_done = False         # Not done explicitly until approved
        
        # We generally DO NOT update date until verified, 
        # but to stop them from being locked out we could? 
        # No, requirements say "when admin will approve then only Membership is updated"
        
        db.session.commit()
    
    # Redirect back depending on role
    if session.get("role") == "admin":
        return redirect("/members")
    else:
        return redirect("/user/dashboard")

# ---------------- APPROVE PAYMENT (ADMIN) ----------------
@app.route("/approve_payment/<int:id>")
def approve_payment(id):
    if session.get("role") != "admin":
        return redirect("/")
        
    member = Member.query.get_or_404(id)
    if member.payment_status == "Pending":
        today = datetime.now().strftime("%Y-%m-%d")
        
        member.payment_status = "Paid"
        member.payment_done = True
        member.last_fee_date = today     # 👈 Cycle starts NOW on approval
        member.sms_sent_count = 0
        member.last_sms_date = None
        
        db.session.commit()
        
    return redirect("/members")

# ---------------- VIEW MEMBERS (ADMIN) ----------------
@app.route("/members")
def members():
    if session.get("role") != "admin":
        return redirect("/")

    today = datetime.now().date()
    today_str = today.strftime("%Y-%m-%d")

    all_members = Member.query.all()

    for m in all_members:
        # Reset payment_done if it's not today
        if m.payment_done and m.last_fee_date != today_str:
            m.payment_done = False
            db.session.commit()

        try:
            # Handle missing dates
            if m.last_fee_date:
                last_fee = datetime.strptime(m.last_fee_date, "%Y-%m-%d").date()
                plan_days = PLAN_DAYS.get(m.plan, 31)
                expiry = last_fee + timedelta(days=plan_days)
                m.days_left = max((expiry - today).days, 0)
            else:
                m.days_left = 0
        except:
            m.days_left = 0

    return render_template("members.html", members=all_members, today=today_str)

# ---------------- EDIT MEMBER ----------------
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_member(id):
    if session.get("role") != "admin":
        return redirect("/")

    m = Member.query.get_or_404(id)

    if request.method == "POST":
        old_plan = m.plan
        new_plan = request.form["plan"]

        m.name = request.form["name"]
        m.phone = request.form["phone"]
        m.fees = request.form["fees"]
        m.plan = new_plan
        
        # Admin can manually update diet/workout if they want (optional, implemented by re-generating if goal changes?)
        # For now, keep it simple. User updates their own stats.

        # 🔁 PLAN CHANGE → NEW CYCLE
        if old_plan != new_plan:
            m.last_fee_date = datetime.now().strftime("%Y-%m-%d")
            m.sms_sent_count = 0
            m.last_sms_date = None
            m.payment_done = False

        db.session.commit()
        return redirect("/members")

    return render_template("edit_member.html", m=m)


# ---------------- DELETE MEMBER ----------------
@app.route("/delete/<int:id>")
def delete(id):
    if session.get("role") != "admin":
        return redirect("/")

    member = Member.query.get(id)
    if member:
        db.session.delete(member)
        db.session.commit()

    return redirect("/members")

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
