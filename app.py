
from werkzeug.utils import secure_filename
from PIL import Image
import uuid

from flask import Flask, render_template, redirect, url_for, request, flash, send_from_directory, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from forms import LoginForm
from models import db, User, Student
import os
import pandas as pd
from pathlib import Path

app = Flask(__name__, instance_relative_config=True)

print("APP LOCATION:", app.root_path)
print("TEMPLATE LOCATION:", app.template_folder)
print("TEMPLATE PATH:", app.jinja_loader.searchpath)

app.config['SECRET_KEY'] = 'my-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.route('/')
def home():
    return render_template('home.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        print("REGISTER BUTTON CLICKED!")


        if not email or not password:
            print("Validation failed.")
            flash("Please fill in all fields.")
            return redirect(url_for('register'))

        print("Form submitted!")

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Email already registered.")
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)

        new_user = User(
    email=email,
    password=hashed_password,
    role='viewer'
    )

        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful!")
        return redirect(url_for('login'))

    return render_template('register.html')



@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()

    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()

        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash("Logged in successfully.")
            return redirect(url_for('students'))
        else:
            flash("Invalid email or password.")


    return render_template('login.html', form=form)



@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for('home'))


@app.route('/students')
@login_required
def students():
    student_list = Student.query.all()

    return render_template(
        'students.html',
        students=student_list
    )


@app.route('/add-student', methods=['POST'])
@login_required
def add_student():

    if current_user.role != 'admin':
        flash('Access denied! Admin only.')
        return redirect(url_for('students'))

    name = request.form['name']
    email = request.form['email']

    existing_student = Student.query.filter_by(
        email=email
    ).first()

    if existing_student:
        flash('Student email already exists.')
        return redirect(url_for('students'))

    student = Student(
        full_name=name,
        email=email
    )

    db.session.add(student)
    db.session.commit()

    flash('Student successfully added!')

    return redirect(url_for('students'))


@app.route('/delete-student/<int:id>')
@login_required
def delete_student(id):

    if current_user.role != 'admin':
        flash('Access denied! Admin only.')
        return redirect(url_for('students'))

    student = Student.query.get_or_404(id)

    db.session.delete(student)
    db.session.commit()

    flash('Student successfully deleted!')

    return redirect(url_for('students'))


# ==========================================
# RESEARCH DASHBOARD
# ==========================================

ANALYSIS_DIR = (
    Path(app.root_path)
    / 'outputs'
    / 'analysis'
)


@app.route('/research-dashboard')
@login_required
def research_dashboard():

    requests_file = (
        Path(app.root_path)
        / 'data'
        / 'processed'
        / 'processed_requests.csv'
    )

    model_file = (
        ANALYSIS_DIR
        / 'latency_analysis_by_model.csv'
    )

    provider_file = (
        Path(app.root_path)
        / 'data'
        / 'processed'
        / 'summary_by_provider.csv'
    )

    spikes_file = ANALYSIS_DIR / 'latency_spikes.csv'

    # Check required files

    required_files = [
        requests_file,
        model_file,
        provider_file,
        spikes_file
    ]

    for file in required_files:
        if not file.exists():
            flash(f'Research data file not found: {file.name}')
            return redirect(url_for('students'))

    # Load research data

    requests_df = pd.read_csv(requests_file)
    model_df = pd.read_csv(model_file)
    provider_df = pd.read_csv(provider_file)
    spikes_df = pd.read_csv(spikes_file)

 
    # Calculate dashboard statistics

    valid_requests = requests_df.dropna(
        subset=[
            'request_duration_ms',
            'ttft_ms',
            'model',
            'provider'
        ]
    ).copy()

    valid_requests = valid_requests[
        (valid_requests['request_duration_ms'] >= 0) &
        (valid_requests['ttft_ms'] >= 0)
    ]

    total_requests = len(valid_requests)
    total_spikes = len(spikes_df)

    spike_percentage = (
        (total_spikes / total_requests) * 100
        if total_requests > 0 else 0
    )

    total_models = valid_requests['model'].nunique()
    total_providers = valid_requests['provider'].nunique()

    # Convert tables into template-friendly records

    model_data = model_df.to_dict(orient='records')
    provider_data = provider_df.to_dict(orient='records')
    spike_data = spikes_df.head(10).to_dict(orient='records')


    # Convert tables into template-friendly records

    model_data = model_df.to_dict(orient='records')
    provider_data = provider_df.to_dict(orient='records')

    spike_data = spikes_df.head(10).to_dict(orient='records')

    return render_template(
        'research_dashboard.html',

        total_requests=total_requests,
        total_spikes=total_spikes,
        spike_percentage=spike_percentage,
        total_models=total_models,
        total_providers=total_providers,

        model_data=model_data,
        provider_data=provider_data,
        spike_data=spike_data
    )


# ==========================================
# RESEARCH GRAPH FILES
# ==========================================

@app.route('/research-graph/<filename>')
@login_required
def research_graph(filename):

    allowed_files = {
        'latency_distribution.png',
        'model_latency_comparison.png',
        'ttft_distribution.png'
    }

    if filename not in allowed_files:
        return render_template('404.html'), 404

    return send_from_directory(
        ANALYSIS_DIR,
        filename
    )


# ==========================================
# INTERACTIVE RESEARCH DASHBOARD
# ==========================================

@app.route('/interactive-research')
@login_required
def interactive_research():

    requests_file = (
        Path(app.root_path)
        / 'data'
        / 'processed'
        / 'processed_requests.csv'
    )

    df = pd.read_csv(requests_file)

    df = df.dropna(
        subset=[
            'model',
            'provider',
            'request_duration_ms',
            'ttft_ms'
        ]
    )

    df = df[
        (df['request_duration_ms'] >= 0) &
        (df['ttft_ms'] >= 0)
    ]

    models = sorted(df['model'].unique().tolist())
    providers = sorted(df['provider'].unique().tolist())

    return render_template(
        'interactive_research.html',
        models=models,
        providers=providers
    )


# ==========================================
# INTERACTIVE LATENCY DATA API
# ==========================================

@app.route('/api/interactive-latency')
@login_required
def interactive_latency_data():

    requests_file = (
        Path(app.root_path)
        / 'data'
        / 'processed'
        / 'processed_requests.csv'
    )

    df = pd.read_csv(requests_file)

    df = df.dropna(
        subset=[
            'model',
            'provider',
            'request_duration_ms',
            'ttft_ms'
        ]
    ).copy()

    df = df[
        (df['request_duration_ms'] >= 0) &
        (df['ttft_ms'] >= 0)
    ]

    # Get selected filters

    selected_model = request.args.get('model', 'All')
    selected_provider = request.args.get('provider', 'All')

    if selected_model != 'All':
        df = df[df['model'] == selected_model]

    if selected_provider != 'All':
        df = df[df['provider'] == selected_provider]

    if df.empty:
        return jsonify({
            'error': 'No records found for the selected filters.'
        }), 404

    # Calculate statistics

    duration = df['request_duration_ms']
    ttft = df['ttft_ms']

    statistics = {
        'total_requests': int(len(df)),
        'average_latency': round(float(duration.mean()), 2),
        'median_latency': round(float(duration.median()), 2),
        'p95_latency': round(float(duration.quantile(0.95)), 2),
        'average_ttft': round(float(ttft.mean()), 2)
    }

    # Prepare model comparison data

    model_groups = df.groupby('model')['request_duration_ms']

    model_comparison = {
        'models': list(model_groups.groups.keys()),
        'average': [
            round(float(model_groups.mean()[m]), 2)
            for m in model_groups.groups.keys()
        ],
        'median': [
            round(float(model_groups.median()[m]), 2)
            for m in model_groups.groups.keys()
        ]
    }

    # Prepare chart data

    chart_data = {
        'request_duration': duration.tolist(),
        'ttft': ttft.tolist(),
        'models': df['model'].astype(str).tolist()
    }

    return jsonify({
        'statistics': statistics,
        'model_comparison': model_comparison,
        'chart_data': chart_data
    })

from flask import send_file
from io import BytesIO


# ==========================================
# PART 9: LATENCY SPIKE INVESTIGATION
# ==========================================

def load_latency_records():

    file_path = (
        Path(app.root_path)
        / 'data'
        / 'processed'
        / 'processed_requests.csv'
    )

    df = pd.read_csv(file_path)

    df = df.dropna(
        subset=[
            'session_id',
            'model',
            'provider',
            'request_duration_ms',
            'ttft_ms'
        ]
    ).copy()

    df = df[
        (df['request_duration_ms'] >= 0) &
        (df['ttft_ms'] >= 0)
    ].copy()

    # Calculate P95 thresholds using all valid records
    # separately for each model.

    thresholds = (
        df.groupby('model')['request_duration_ms']
        .quantile(0.95)
    )

    df['model_p95_threshold_ms'] = (
        df['model'].map(thresholds)
    )

    df['is_latency_spike'] = (
        df['request_duration_ms'] >
        df['model_p95_threshold_ms']
    )

    return df


def filter_latency_records(df):

    model = request.args.get('model', 'All')
    provider = request.args.get('provider', 'All')
    search = request.args.get('search', '').strip()

    sort = request.args.get(
        'sort',
        'highest'
    )

    spike_filter = request.args.get(
        'spike',
        'All'
    )

    if model != 'All':
        df = df[df['model'] == model]

    if provider != 'All':
        df = df[df['provider'] == provider]

    if search:
        df = df[
            df['session_id'].astype(str).str.contains(
                search,
                case=False,
                na=False
            )
        ]

    if spike_filter == 'Yes':
        df = df[df['is_latency_spike']]

    elif spike_filter == 'No':
        df = df[~df['is_latency_spike']]

    if sort == 'lowest':
        df = df.sort_values(
            'request_duration_ms',
            ascending=True
        )

    elif sort == 'ttft':
        df = df.sort_values(
            'ttft_ms',
            ascending=False
        )

    else:
        df = df.sort_values(
            'request_duration_ms',
            ascending=False
        )

    return df


# ==========================================
# INVESTIGATION PAGE
# ==========================================

@app.route('/latency-investigation')
@login_required
def latency_investigation():

    df = load_latency_records()

    models = sorted(
        df['model'].unique().tolist()
    )

    providers = sorted(
        df['provider'].unique().tolist()
    )

    return render_template(
        'latency_investigation.html',
        models=models,
        providers=providers
    )


# ==========================================
# SEARCH AND FILTER API
# ==========================================

@app.route('/api/latency-records')
@login_required
def latency_records_api():

    df = load_latency_records()

    filtered = filter_latency_records(df)

    total_records = len(filtered)

    total_spikes = int(
        filtered['is_latency_spike'].sum()
    )

    try:
        page = max(
            1,
            int(request.args.get('page', 1))
        )
    except ValueError:
        page = 1

    per_page = 100

    start = (page - 1) * per_page

    page_data = filtered.iloc[
        start:start + per_page
    ]

    columns = [
        'session_id',
        'day',
        'model',
        'provider',
        'request_duration_ms',
        'ttft_ms',
        'prompt_tokens',
        'completion_tokens',
        'model_p95_threshold_ms',
        'is_latency_spike'
    ]

    records = page_data[columns].to_dict(
        orient='records'
    )

    # Convert values into JSON-compatible values.

    records = [
        {
            key: (
                value.item()
                if hasattr(value, 'item')
                else value
            )
            for key, value in record.items()
        }
        for record in records
    ]

    return jsonify({
        'records': records,
        'total_records': total_records,
        'total_spikes': total_spikes,
        'page': page,
        'per_page': per_page,
        'total_pages': (
            (total_records + per_page - 1)
            // per_page
        )
    })


# ==========================================
# EXPORT FILTERED RECORDS
# ==========================================

@app.route('/export-latency-records')
@login_required
def export_latency_records():

    df = load_latency_records()

    filtered = filter_latency_records(df)

    columns = [
        'session_id',
        'day',
        'model',
        'provider',
        'request_duration_ms',
        'ttft_ms',
        'prompt_tokens',
        'completion_tokens',
        'model_p95_threshold_ms',
        'is_latency_spike'
    ]

    export_df = filtered[columns]

    csv_data = export_df.to_csv(index=False)

    output = BytesIO(
        csv_data.encode('utf-8')
    )

    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name='latency_investigation.csv'
    )


# ==========================================
# PART 10: RESEARCH REPORTING AND PRESENTATION
# ==========================================

def generate_group_statistics(df, group_column):

    results = []

    for group_name, group in df.groupby(group_column):

        duration = pd.to_numeric(
            group['request_duration_ms'],
            errors='coerce'
        ).dropna()

        ttft = pd.to_numeric(
            group['ttft_ms'],
            errors='coerce'
        ).dropna()

        results.append({

            'name': str(group_name),

            'total_requests': int(len(group)),

            'average_latency_ms': round(
                float(duration.mean()), 2
            ),

            'median_latency_ms': round(
                float(duration.median()), 2
            ),

            'p95_latency_ms': round(
                float(duration.quantile(0.95)), 2
            ),

            'average_ttft_ms': round(
                float(ttft.mean()), 2
            ),

            'latency_spikes': int(
                group['is_latency_spike'].sum()
            )

        })

    return results


# ==========================================
# RESEARCH REPORT PAGE
# ==========================================

@app.route('/research-report')
@login_required
def research_report():

    return render_template('research_report.html')


# ==========================================
# AUTOMATED STATISTICAL FINDINGS API
# ==========================================

@app.route('/api/research-findings')
@login_required
def research_findings():

    df = load_latency_records()

    if df.empty:
        return jsonify({
            'error': 'No valid research records found.'
        }), 404

    duration = pd.to_numeric(
        df['request_duration_ms'],
        errors='coerce'
    ).dropna()

    ttft = pd.to_numeric(
        df['ttft_ms'],
        errors='coerce'
    ).dropna()

    prompt_tokens = pd.to_numeric(
        df['prompt_tokens'],
        errors='coerce'
    ).fillna(0)

    completion_tokens = pd.to_numeric(
        df['completion_tokens'],
        errors='coerce'
    ).fillna(0)

    total_requests = len(df)

    total_spikes = int(
        df['is_latency_spike'].sum()
    )

    spike_percentage = (
        total_spikes / total_requests
    ) * 100

    # Overall statistical findings

    statistics = {

        'total_requests': int(total_requests),

        'total_sessions': int(
            df['session_id'].nunique()
        ),

        'total_models': int(
            df['model'].nunique()
        ),

        'total_providers': int(
            df['provider'].nunique()
        ),

        'average_latency_ms': round(
            float(duration.mean()), 2
        ),

        'median_latency_ms': round(
            float(duration.median()), 2
        ),

        'p95_latency_ms': round(
            float(duration.quantile(0.95)), 2
        ),

        'p99_latency_ms': round(
            float(duration.quantile(0.99)), 2
        ),

        'average_ttft_ms': round(
            float(ttft.mean()), 2
        ),

        'total_input_tokens': int(
            prompt_tokens.sum()
        ),

        'total_output_tokens': int(
            completion_tokens.sum()
        ),

        'average_input_tokens': round(
            float(prompt_tokens.mean()), 2
        ),

        'average_output_tokens': round(
            float(completion_tokens.mean()), 2
        ),

        'total_latency_spikes': total_spikes,

        'spike_percentage': round(
            float(spike_percentage), 2
        ),

        'start_date': str(df['day'].min()),

        'end_date': str(df['day'].max())

    }

    # Model and provider comparisons

    model_comparison = generate_group_statistics(
        df,
        'model'
    )

    provider_comparison = generate_group_statistics(
        df,
        'provider'
    )

    return jsonify({

        'statistics': statistics,

        'model_comparison': model_comparison,

        'provider_comparison': provider_comparison

    })


@app.route('/download-research-report')
@login_required
def download_research_report():

    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle
    )
    from xml.sax.saxutils import escape

    # Get actual statistical findings from existing API

    api_response = research_findings()

    if isinstance(api_response, tuple):
        api_response, status_code = api_response

        if status_code != 200:
            return api_response, status_code

    data = api_response.get_json()

    stats = data['statistics']

    buffer = BytesIO()

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=35,
        leftMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'ReportTitle',
        parent=styles['Title'],
        alignment=TA_CENTER,
        fontSize=20,
        spaceAfter=10
    )

    heading_style = styles['Heading2']
    normal_style = styles['BodyText']

    elements = []

    # TITLE

    elements.append(
        Paragraph(
            "LLM PERFORMANCE RESEARCH REPORT",
            title_style
        )
    )

    elements.append(
        Paragraph(
            "AIP-01 | Automated LLM Performance Analysis",
            ParagraphStyle(
                'Subtitle',
                parent=normal_style,
                alignment=TA_CENTER
            )
        )
    )

    elements.append(Spacer(1, 20))

    # OVERALL STATISTICS

    elements.append(
        Paragraph("1. Overall Statistical Findings", heading_style)
    )

    statistics_data = [
        ['Measurement', 'Result'],
        ['Total Requests', f"{stats['total_requests']:,}"],
        ['Unique Sessions', f"{stats['total_sessions']:,}"],
        ['AI Models', str(stats['total_models'])],
        ['Providers', str(stats['total_providers'])],
        ['Average Latency', f"{stats['average_latency_ms']:,.2f} ms"],
        ['Median Latency', f"{stats['median_latency_ms']:,.2f} ms"],
        ['P95 Latency', f"{stats['p95_latency_ms']:,.2f} ms"],
        ['P99 Latency', f"{stats['p99_latency_ms']:,.2f} ms"],
        ['Average TTFT', f"{stats['average_ttft_ms']:,.2f} ms"],
        ['Average Input Tokens', f"{stats['average_input_tokens']:,.2f}"],
        ['Average Output Tokens', f"{stats['average_output_tokens']:,.2f}"],
        ['Total Input Tokens', f"{stats['total_input_tokens']:,}"],
        ['Total Output Tokens', f"{stats['total_output_tokens']:,}"],
        ['Latency Spikes', f"{stats['total_latency_spikes']:,}"],
        ['Spike Percentage', f"{stats['spike_percentage']:.2f}%"],
        ['Start Date', str(stats['start_date'])],
        ['End Date', str(stats['end_date'])]
    ]

    statistics_table = Table(
        statistics_data,
        colWidths=[250, 250]
    )

    statistics_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#263B5E')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 7),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')
    ]))

    elements.append(statistics_table)
    elements.append(Spacer(1, 20))

    # MODEL AND PROVIDER COMPARISON

    def add_comparison_table(title, records):

        elements.append(
            Paragraph(escape(title), heading_style)
        )

        headers = [
            'Name',
            'Requests',
            'Average (ms)',
            'Median (ms)',
            'P95 (ms)',
            'Average TTFT (ms)',
            'Spikes'
        ]

        table_data = [headers]

        for record in records:

            table_data.append([
                Paragraph(
                    escape(str(record['name'])),
                    normal_style
                ),
                f"{record['total_requests']:,}",
                f"{record['average_latency_ms']:,.2f}",
                f"{record['median_latency_ms']:,.2f}",
                f"{record['p95_latency_ms']:,.2f}",
                f"{record['average_ttft_ms']:,.2f}",
                f"{record['latency_spikes']:,}"
            ])

        comparison_table = Table(
            table_data,
            colWidths=[120, 65, 85, 85, 75, 100, 55],
            repeatRows=1
        )

        comparison_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#263B5E')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')
        ]))

        elements.append(comparison_table)
        elements.append(Spacer(1, 20))

    add_comparison_table(
        "2. Model Performance Comparison",
        data['model_comparison']
    )

    add_comparison_table(
        "3. Provider Performance Comparison",
        data['provider_comparison']
    )

    # METHODOLOGY

    elements.append(
        Paragraph("4. Research Methodology", heading_style)
    )

    methodology = """
    This study uses a quantitative descriptive approach to examine
    the latency and token usage of Large Language Model requests.

    The analysis uses the processed_requests.csv dataset.

    Research variables include request duration, Time to First Token
    (TTFT), input and output token usage, AI model, provider, and
    latency spike classification.

    Statistical methods include mean, median, 95th percentile,
    99th percentile, frequency, percentage, and group comparison.

    Latency spikes are identified when a request exceeds the
    P95 latency threshold of its corresponding AI model.
    """

    elements.append(
        Paragraph(
            escape(methodology).replace('\n', '<br/>'),
            normal_style
        )
    )

    elements.append(Spacer(1, 15))

    # RESULTS AND DISCUSSION

    elements.append(
        Paragraph(
            "5. Results and Discussion",
            heading_style
        )
    )

    # Identify slowest model

    slowest_model = max(
        data['model_comparison'],
        key=lambda x: x['average_latency_ms']
    )

    # Identify model with most latency spikes

    highest_spike_model = max(
        data['model_comparison'],
        key=lambda x: x['latency_spikes']
    )

    # Exclude providers with only one request
    # for the main provider comparison

    providers_with_multiple_requests = [
        provider
        for provider in data['provider_comparison']
        if provider['total_requests'] > 1
    ]

    slowest_provider = max(
        providers_with_multiple_requests,
        key=lambda x: x['average_latency_ms']
    )

    # Identify highest observed provider average

    highest_observed_provider = max(
        data['provider_comparison'],
        key=lambda x: x['average_latency_ms']
    )

    # Prepare discussion text

    discussion = f"""
    A total of {stats['total_requests']:,} valid LLM requests
    from {stats['start_date']} to {stats['end_date']}
    were included in the analysis.

    The overall average request latency was
    {stats['average_latency_ms']:,.2f} milliseconds,
    while the median latency was
    {stats['median_latency_ms']:,.2f} milliseconds.

    The P95 latency was
    {stats['p95_latency_ms']:,.2f} milliseconds,
    and the P99 latency was
    {stats['p99_latency_ms']:,.2f} milliseconds.

    The average Time to First Token (TTFT) was
    {stats['average_ttft_ms']:,.2f} milliseconds.

    The analysis identified
    {stats['total_latency_spikes']:,} latency spikes,
    representing {stats['spike_percentage']:.2f} percent
    of all valid requests.

    Among the five AI models, {slowest_model['name']}
    recorded the highest average latency at
    {slowest_model['average_latency_ms']:,.2f} milliseconds.

    Meanwhile, {highest_spike_model['name']}
    recorded the highest number of latency spikes,
    with {highest_spike_model['latency_spikes']:,} detected spikes.

    Among providers with more than one recorded request,
    Provider {slowest_provider['name']} had the highest
    average latency at
    {slowest_provider['average_latency_ms']:,.2f} milliseconds,
    based on {slowest_provider['total_requests']:,} requests.

    Provider {highest_observed_provider['name']} recorded
    the highest observed provider average latency at
    {highest_observed_provider['average_latency_ms']:,.2f}
    milliseconds. However, this result was based on only
    {highest_observed_provider['total_requests']:,} request
    and should therefore be interpreted with caution.
    """

    elements.append(
        Paragraph(
            escape(discussion).replace('\n', '<br/>'),
            normal_style
        )
    )

    elements.append(Spacer(1, 15))


    # CONCLUSION AND RECOMMENDATIONS

    elements.append(
        Paragraph("6. Conclusions and Recommendations", heading_style)
    )

    conclusion = """
    The results indicate that LLM request latency varies across
    models and providers. Performance should be evaluated using
    average latency, median latency, TTFT, and percentile values
    rather than relying on a single measurement.

    Recommendations:

    1. Monitor latency spikes regularly.
    2. Compare models and providers using consistent measurements.
    3. Examine TTFT and token usage alongside request duration.
    4. Conduct further analysis using larger datasets and longer
    observation periods.

    These findings describe the observed dataset and do not
    independently establish the causes of performance differences.
    """

    elements.append(
        Paragraph(
            escape(conclusion).replace('\n', '<br/>'),
            normal_style
        )
    )

    # GENERATE PDF

    pdf.build(elements)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name='LLM_Research_Report.pdf',
        mimetype='application/pdf'
    )



@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():

    if request.method == 'POST':

        display_name = request.form['display_name']
        image = request.files.get('profile_image')

        if image and image.filename:

            filename = secure_filename(image.filename)

            allowed_extensions = {'jpg', 'jpeg', 'png'}

            if '.' not in filename:
                flash('Invalid image filename.')
                return redirect(url_for('profile'))

            extension = filename.rsplit('.', 1)[-1].lower()

            if extension not in allowed_extensions:
                flash('Only JPG, JPEG, and PNG files are allowed.')
                return redirect(url_for('profile'))

            try:
                image_data = Image.open(image.stream)

                expected_format = {
                    'jpg': 'JPEG',
                    'jpeg': 'JPEG',
                    'png': 'PNG'
                }

                if image_data.format != expected_format[extension]:
                    flash('Invalid image format.')
                    return redirect(url_for('profile'))

                image_data.verify()

            except Exception:
                flash('Uploaded file is not a valid image.')
                return redirect(url_for('profile'))

            image.stream.seek(0)

            new_filename = uuid.uuid4().hex + '.' + extension

            upload_folder = os.path.join(
                app.static_folder,
                'uploads'
            )

            os.makedirs(upload_folder, exist_ok=True)

            image.save(
                os.path.join(upload_folder, new_filename)
            )

            current_user.image_filename = new_filename

        current_user.display_name = display_name

        db.session.commit()

        flash('Profile updated successfully!')

        return redirect(url_for('profile'))

    return render_template(
        'profile.html',
        user=current_user
    )


if __name__ == '__main__':
    os.makedirs(app.instance_path, exist_ok=True)

    with app.app_context():
        db.create_all()

    app.run(debug=True)