"""
Hospital Billing Process Mining Dashboard - Main Flask Application
An academic-grade Process Mining dashboard for Hospital Billing analysis.
"""
import os
import json
import pm4py
import pandas as pd

# Add Graphviz to PATH if installed
graphviz_path = r"C:\Program Files\Graphviz\bin"
if os.path.exists(graphviz_path):
    os.environ["PATH"] = graphviz_path + os.pathsep + os.environ.get("PATH", "")

from flask import Flask, render_template, request, jsonify, Response, stream_with_context
from werkzeug.utils import secure_filename
from config import Config
from modules.openai_client import OpenAIClient
from modules.process_mining import ProcessMiningEngine
from modules.ltl_verification import LTLVerifier
from modules.anomaly_detection import AnomalyDetector, ActivityPredictor
from modules.preprocessing import DataPreprocessor
from modules.ai_analysis import AIAnalyst
from modules.gemini_client import GeminiClient
import markdown
import glob
import base64

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)
Config.init_app(app)

# Initialize modules
pm_engine = ProcessMiningEngine(output_folder=Config.OUTPUT_FOLDER)
ltl_verifier = LTLVerifier()
anomaly_detector = AnomalyDetector()
activity_predictor = ActivityPredictor()
activity_predictor = ActivityPredictor()
preprocessor = DataPreprocessor()
ai_analyst = AIAnalyst(pm_engine)
openai_client = None
gemini_client = None

def get_gemini_client():
    global gemini_client
    if gemini_client is None:
        try:
            gemini_client = GeminiClient(api_key=Config.GEMINI_API_KEY)
        except Exception as e:
            print(f"Warning: Could not initialize Gemini client: {e}")
    return gemini_client

def get_openai_client():
    """Get or create OpenAI client."""
    global openai_client
    if openai_client is None:
        try:
            openai_client = OpenAIClient(
                api_key=Config.OPENAI_API_KEY,
                model=Config.OPENAI_MODEL
            )
        except Exception as e:
            print(f"Warning: Could not initialize OpenAI client: {e}")
    return openai_client


def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


# ============= ROUTES =============

@app.route('/')
def index():
    """Render main dashboard page."""
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle file upload and initial parsing."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Allowed: CSV, XES'}), 400
    
    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # Parse file based on extension
        ext = filename.rsplit('.', 1)[1].lower()
        if ext == 'csv':
            summary = pm_engine.load_csv(filepath)
        else:
            summary = pm_engine.load_xes(filepath)
        
        # Set log in LTL verifier and anomaly detector
        ltl_verifier.set_log(pm_engine.log)
        anomaly_detector.set_log(pm_engine.log)
        activity_predictor.train(pm_engine.log)
        ai_analyst.set_data(pm_engine.log)
        
        # Add context to OpenAI client
        client = get_openai_client()
        if client:
            context = f"""
Dataset loaded: {filename}
Total events: {summary.get('total_events', 'N/A')}
Unique activities: {summary.get('unique_activities', 'N/A')}
Unique cases: {summary.get('unique_cases', 'N/A')}
Top activities: {json.dumps(summary.get('top_activities', {}), indent=2)}
"""
            client.add_context(context)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'summary': summary
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/analyze', methods=['POST'])
def analyze():
    """Run process mining analysis."""
    data = request.get_json() or {}
    algorithm = data.get('algorithm', 'inductive')
    params = data.get('params', {})
    
    try:
        if algorithm == 'alpha':
            result = pm_engine.run_alpha_miner()
        elif algorithm == 'heuristics':
            threshold = params.get('threshold', 0.5)
            result = pm_engine.run_heuristics_miner(threshold=threshold)
        else:  # inductive (default)
            noise = params.get('noise_threshold', 0.0)
            result = pm_engine.run_inductive_miner(noise_threshold=noise)
        
        # Convert visualization path to URL (extract relative path from absolute)
        if result.get('visualization'):
            viz_path = result['visualization'].replace('\\', '/')
            # Extract just the static/... part
            if 'static/' in viz_path:
                viz_path = viz_path[viz_path.index('static/'):]
            result['visualization_url'] = '/' + viz_path
        else:
            result['visualization_url'] = None
        
        return jsonify({'success': True, 'result': result})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/conformance', methods=['POST'])
def run_conformance():
    """Run conformance checking explicitly."""
    try:
        metrics = pm_engine.calculate_conformance_metrics()
        return jsonify({'success': True, 'metrics': metrics})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/analytics', methods=['GET'])
def get_analytics():
    """Get extended analytics and model statistics."""
    try:
        stats = pm_engine.get_extended_statistics()
        model_stats = pm_engine.get_model_statistics()
        bottlenecks = pm_engine.get_petri_bottlenecks()
        return jsonify({
            'success': True,
            'stats': stats,
            'model_stats': model_stats,
            'bottlenecks': bottlenecks
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/chat/context', methods=['POST'])
def update_chat_context():
    """Update the LLM context based on user navigation or state change."""
    try:
        data = request.get_json() or {}
        panel_id = data.get('panel_id')
        
        client = get_openai_client()
        if client:
            if panel_id == 'analytics':
                report = ai_analyst.generate_llm_report()
                context = f"User is viewing the Analytics dashboard. Complete Process Report:\n\n{report}"
            else:
                context = f"User is now viewing the '{panel_id}' panel."
            
            client.add_context(context)
            return jsonify({'success': True})
        return jsonify({'error': 'Client not available'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/verify-ltl', methods=['POST'])
def verify_ltl():
    """Verify LTL properties on the event log."""
    data = request.get_json() or {}
    pattern = data.get('pattern', 'response')
    activity_a = data.get('activity_a')
    activity_b = data.get('activity_b')
    
    try:
        # Map Hospital Billing specific patterns to generic patterns
        pattern_mapping = {
            'billing_completion': 'response',    # G(NEW -> F(BILLED))
            'code_validation': 'response',       # G(RELEASE -> F(CODE OK))
            'rejection_handling': 'response',    # G(REJECT -> F(REOPEN))
            'new_first': 'precedence',           # FIN only after NEW
            'no_code_error': 'absence'           # G(¬CODE ERROR)
        }
        
        # Convert Hospital Billing patterns to generic patterns
        effective_pattern = pattern_mapping.get(pattern, pattern)
        
        if effective_pattern == 'response':
            result = ltl_verifier.verify_response_pattern(activity_a, activity_b)
        elif effective_pattern == 'precedence':
            result = ltl_verifier.verify_precedence_pattern(activity_a, activity_b)
        elif effective_pattern == 'existence':
            min_occ = data.get('min_occurrences', 1)
            result = ltl_verifier.verify_existence_pattern(activity_a, min_occ)
        elif effective_pattern == 'absence':
            result = ltl_verifier.verify_absence_pattern(activity_a)
        else:
            return jsonify({'error': 'Unknown pattern type'}), 400
        
        return jsonify({'success': True, 'result': result})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/activities', methods=['GET'])
def get_activities():
    """Get list of available activities."""
    activities = ltl_verifier.get_available_activities()
    return jsonify({'activities': activities})


# ============= PREPROCESSING ROUTE =============

@app.route('/api/preprocess', methods=['POST'])
def preprocess_data():
    """Apply preprocessing operations to the event log."""
    try:
        data = request.get_json() or {}
        
        if pm_engine.log is None:
            return jsonify({'error': 'No data loaded'}), 400
        
        # 1. Convert current Event Log to DataFrame for preprocessing
        current_df = pm4py.convert_to_dataframe(pm_engine.log)
        preprocessor.set_data(current_df)
        
        applied_ops = []
        
        # 2. Apply Filters
        
        # Filter Incomplete Traces (Simple heuristic: require Start and End activities if known, 
        # or just minimum length > 1)
        if data.get('filter_incomplete', False):
            # A common heuristic: remove traces with only 1 event if that's considered incomplete
            # Real complete trace filtering requires knowing the process model start/end
            # specific to log. For now, we drop single-event cases as a safe proxy or 
            # if we had start/end notation.
            pass # TODO: Implement robust completeness check if start/end known
            
        # Filter Outliers (Trace Length based)
        if data.get('filter_outliers', False):
             # Calculate Z-scores of lengths
             # We can use the AnomalyDetector logic or do it here
             lengths = preprocessor.processed_df.groupby('case:concept:name').size()
             mean_len = lengths.mean()
             std_len = lengths.std()
             if std_len > 0:
                 valid_cases = lengths[abs(lengths - mean_len) < 3 * std_len].index
                 preprocessor.processed_df = preprocessor.processed_df[
                     preprocessor.processed_df['case:concept:name'].isin(valid_cases)
                 ]
                 applied_ops.append("removed outliers (>3σ)")

        # Filter Duplicates
        if data.get('filter_duplicates', False):
            preprocessor.remove_duplicates()
            applied_ops.append("removed duplicates")

        # Normalize Timestamps (Sort)
        if data.get('normalize_timestamps', False):
            if 'time:timestamp' in preprocessor.processed_df.columns:
                preprocessor.processed_df.sort_values(
                    ['case:concept:name', 'time:timestamp'], inplace=True
                )
                applied_ops.append("normalized timestamps")

        # Handle Missing Values (Drop rows where core columns are NaN)
        if data.get('handle_missing', False):
            preprocessor.remove_null_activities()
            applied_ops.append("handled missing values")

        # Synthetic Variants
        if data.get('synthetic_variants', False):
            # Add 2-3 synthetic cases just for demo/augmentation
            preprocessor.generate_synthetic_cases(num_cases=3)
            applied_ops.append("added synthetic variants")

        # 3. Write back to ProcessMiningEngine
        # Only update if changes were made
        if applied_ops:
            # Re-convert to Event Log
            new_log = pm4py.convert_to_event_log(preprocessor.processed_df)
            pm_engine.log = new_log
            
            # Update satellite modules
            ltl_verifier.set_log(pm_engine.log)
            anomaly_detector.set_log(pm_engine.log)
            activity_predictor.train(pm_engine.log)
            
            message = "Applied: " + ", ".join(applied_ops)
        else:
            message = "No changes applied (no options selected or no matching data)."

        # 4. Return new stats
        summary = pm_engine.get_data_summary()
        
        return jsonify({
            'success': True,
            'message': message,
            'summary': summary,
            'filename': 'Preprocessed Data'
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============= SIMPLIFIED LLM/AI ROUTES =============

@app.route('/api/anomalies', methods=['POST'])
def detect_anomalies_simple():
    """Simplified anomaly detection endpoint."""
    try:
        results = anomaly_detector.detect_all_anomalies()
        summary = anomaly_detector.get_anomaly_summary()
        
        # Format for frontend
        anomalies = []
        if summary.get('unusual_traces'):
            for trace in summary['unusual_traces'][:5]:
                anomalies.append({
                    'description': f"Trace {trace.get('case_id', 'N/A')}: unusual length ({trace.get('length', 0)} events)"
                })
        if summary.get('rare_activities'):
            for activity in summary['rare_activities'][:5]:
                anomalies.append({
                    'description': f"Rare activity detected: {activity.get('activity', 'N/A')} ({activity.get('percentage', 0):.2f}%)"
                })
        
        return jsonify({
            'success': True,
            'result': {
                'anomalies': anomalies,
                'summary': summary
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/predict', methods=['POST'])
def predict_next_simple():
    """Simplified prediction endpoint."""
    try:
        data = request.get_json() or {}
        current_activity = data.get('current_activity')
        
        if not current_activity:
            return jsonify({'error': 'No activity provided'}), 400
        
        predictions = activity_predictor.predict_next(current_activity, top_k=5)
        
        return jsonify({
            'success': True,
            'result': {
                'predictions': predictions
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/optimize', methods=['POST'])
def get_optimization_suggestions():
    """Get AI-powered optimization suggestions (Legacy endpoint wrapper)."""
    try:
        insights = ai_analyst.generate_insights()
        # Convert to simple strings for legacy frontend compatibility (if needed temporarily)
        # But we will use the new object structure in the new frontend.
        return jsonify({
            'success': True,
            'result': {
                'suggestions': [i['content'] for i in insights if i['type'] == 'performance'], # Fallback
                'insights': insights # New rich data
            }
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/analyze-full', methods=['GET'])
def analyze_full():
    """Get comprehensive AI analysis: Health Score + Insights."""
    try:
        if pm_engine.log is None:
             return jsonify({'error': 'No data loaded'}), 400
             
        health = ai_analyst.get_process_health_score()
        insights = ai_analyst.generate_insights()
        narrative = ai_analyst.generate_narrative(health, insights)
        
        return jsonify({
            'success': True,
            'health': health,
            'insights': insights,
            'narrative': narrative
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============= ANOMALY DETECTION ROUTES =============

@app.route('/api/anomalies/detect', methods=['POST'])
def detect_anomalies():
    """Run anomaly detection on the event log."""
    try:
        results = anomaly_detector.detect_all_anomalies()
        summary = anomaly_detector.get_anomaly_summary()
        
        return jsonify({
            'success': True,
            'summary': summary,
            'details': results
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/anomalies/unusual-traces', methods=['GET'])
def detect_unusual_traces():
    """Detect traces with unusual lengths."""
    threshold = float(request.args.get('threshold', 2.0))
    result = anomaly_detector.detect_unusual_trace_lengths(threshold_std=threshold)
    return jsonify({'success': True, 'result': result})


@app.route('/api/anomalies/rare-activities', methods=['GET'])
def detect_rare_activities():
    """Detect rare activities."""
    threshold = float(request.args.get('threshold', 1.0))
    result = anomaly_detector.detect_rare_activities(threshold_pct=threshold)
    return jsonify({'success': True, 'result': result})


@app.route('/api/ai/compare', methods=['POST'])
def ai_compare_models():
    """Compare multiple OpenAI models on the same process dataset."""
    try:
        client = get_openai_client()
        if not client:
            return jsonify({'error': 'AI assistant not available.'}), 500
            
        report = ai_analyst.generate_llm_report()
        model_stats = pm_engine.get_model_statistics()
        
        prompt = f"""You are providing a high-level executive summary for a Process Mining project.
        Below is the Process Report and Formal Model Metrics.
        
        {report}
        
        FORMAL MODEL METRICS:
        - Nodes: {model_stats.get('num_places')} places, {model_stats.get('num_transitions')} transitions
        - Arcs: {model_stats.get('num_arcs')}
        - Fitness: {model_stats.get('fitness')}
        - Algorithm: {model_stats.get('discovery_algorithm')}
        
        Please provide your expert opinion on how to optimize this process, focusing on:
        1. Identification of the most critical inefficiency.
        2. A concrete, formal recommendation for optimization.
        3. A prediction of the impact if the recommendation is followed.
        
        BE CONCISE BUT PROFESSIONAL.
        """
        
        g_client = get_gemini_client()
        
        models_to_test = ["gpt-4o-mini", "gpt-4o"]
        results = {}
        
        # OpenAI Models
        for model_name in models_to_test:
            results[model_name] = client.generate_simple(prompt, model=model_name)
            
        # Gemini Models
        if g_client:
            results["gemini-2.5-flash"] = g_client.generate_simple(prompt)
            # You can add more like gemini-1.5-pro if needed
            
        return jsonify({
            'success': True, 
            'comparisons': results,
            'report': report,
            'model_stats': model_stats
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============= PREDICTION ROUTES =============

@app.route('/api/predict/next', methods=['POST'])
def predict_next_activity():
    """Predict the next activity."""
    data = request.get_json() or {}
    current_activity = data.get('activity')
    top_k = data.get('top_k', 5)
    
    if not current_activity:
        return jsonify({'error': 'No activity provided'}), 400
    
    predictions = activity_predictor.predict_next(current_activity, top_k=top_k)
    return jsonify({'success': True, 'predictions': predictions})


@app.route('/api/predict/sequence', methods=['POST'])
def predict_sequence():
    """Predict a sequence of activities."""
    data = request.get_json() or {}
    start_activity = data.get('activity')
    length = data.get('length', 5)
    
    if not start_activity:
        return jsonify({'error': 'No start activity provided'}), 400
    
    sequence = activity_predictor.predict_sequence(start_activity, length=length)
    return jsonify({'success': True, 'sequence': sequence})


@app.route('/api/predict/transitions', methods=['POST'])
def get_transitions():
    """Get transition probabilities for an activity."""
    data = request.get_json() or {}
    activity = data.get('activity')
    
    if not activity:
        return jsonify({'error': 'No activity provided'}), 400
    
    transitions = activity_predictor.get_transition_probabilities(activity)
    return jsonify({'success': True, 'transitions': transitions})


@app.route('/api/report/generate', methods=['POST'])
def generate_final_report():
    """Generates a comprehensive final report with all available data."""
    try:
        # 1. Gather Data
        stats = pm_engine.get_extended_statistics()
        model_stats = pm_engine.get_model_statistics()
        bottlenecks = pm_engine.get_petri_bottlenecks()
        health = ai_analyst.get_process_health_score()
        insights = ai_analyst.generate_insights()
        
        # 2. Gather Images
        img_folder = os.path.join(Config.OUTPUT_FOLDER)
        images = {}
        for img_path in glob.glob(os.path.join(img_folder, "*.png")):
            name = os.path.basename(img_path)
            # Create a relative link for the markdown or embed base64? 
            # For a downloadable HTML report, embedding might be better, but linking is standard.
            images[name] = f"static/images/generated/{name}"

        # 3. Construct Narrative using Gemini if available, else OpenAI
        g_client = get_gemini_client()
        client = get_openai_client()
        
        executive_summary = "Executive Summary not available."
        
        prompt = f"""
        Generate a FINAL EXECUTIVE REPORT for the Process Mining Project.
        
        DATA SUMMARY:
        - Events: {stats.get('total_events', 'N/A')}
        - Cases: {stats.get('unique_cases', 'N/A')}
        - Process Health Score: {health.get('score', 0)}/100
        
        KEY BOTTLENECKS:
        {ai_analyst._format_bottlenecks_for_llm()}
        
        MODEL STATISTICS:
        {model_stats}
        
        Write a professional 3-paragraph executive summary concluding on the state of the process.
        """
        
        if g_client:
            executive_summary = g_client.generate_simple(prompt)
        elif client:
            executive_summary = client.generate_simple(prompt)

        # 4. Assemble Markdown
        md_content = f"""# 🏥 Hospital Billing - Final Process Mining Report
*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}*

## 1. Executive Summary
{executive_summary}

## 2. Process Health & KPIs
- **Health Score**: {health.get('score')}/100 (Grade: {health.get('grade')})
- **Avg Duration**: {health.get('metrics', {}).get('avg_duration_hours')} hours
- **Rework Ratio**: {health.get('metrics', {}).get('rework_ratio')}

## 3. Discovered Process Models
### Petri Nets
The following process models were discovered using different algorithms:

"""
        for name, path in images.items():
            md_content += f"![{name}]({path})\n*Model: {name}*\n\n"

        md_content += f"""
## 4. Bottleneck Analysis
| Activity | Avg Waiting Time (h) | Median Waiting Time (h) | Max (h) | Frequency |
|----------|----------------------|-------------------------|---------|-----------|
"""
        for b in bottlenecks:
            md_content += f"| {b['activity']} | {b['avg_waiting_hours']} | {b.get('median_waiting_hours', '-')} | {b['max_waiting_hours']} | {b['frequency']} |\n"

        md_content += """
## 5. Strategic Recommendations
1. **Reduce Bottlenecks**: Focus on activities with high median waiting times identified above.
2. **Standardize Paths**: High variation indicates lack of standardized operating procedures (SOPs).
3. **Automate**: Activities with high frequency and low complexity should be candidates for RPA.
"""
        
        # Save Report
        report_path = os.path.join(Config.BASE_DIR, 'FINAL_PROCESS_REPORT.md')
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
            
        return jsonify({
            'success': True, 
            'message': 'Report generated successfully', 
            'path': report_path,
            'content': md_content
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============= CHAT ROUTES =============

@app.route('/api/chat', methods=['POST'])
def chat():
    """Chat with AI assistant (streaming)."""
    data = request.get_json() or {}
    message = data.get('message', '')
    image = data.get('image')     # Base64 image
    panel_id = data.get('panel_id')
    
    if not message:
        return jsonify({'error': 'No message provided'}), 400
    
    client = get_openai_client()
    if not client:
        return jsonify({'error': 'AI assistant not available. Check OpenAI API key.'}), 500
    
    # Add context about current panel to the message
    if panel_id:
        context_msg = f"[Context: User is viewing the '{panel_id}' panel]"
        if message:
            message = f"{context_msg} {message}"
        else:
            message = context_msg

    def generate():
        for token in client.generate_stream(message, image_data=image):
            yield f"data: {json.dumps({'token': token})}\n\n"
        yield "data: [DONE]\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'
        }
    )


@app.route('/api/chat/reset', methods=['POST'])
def reset_chat():
    """Reset chat conversation history."""
    client = get_openai_client()
    if client:
        client.reset_conversation()
    return jsonify({'success': True})


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get current data statistics."""
    trace_stats = ltl_verifier.get_trace_statistics()
    data_summary = pm_engine.get_data_summary()
    return jsonify({
        'trace_stats': trace_stats,
        'data_summary': data_summary,
        'metrics': pm_engine.metrics
    })


# ============= MAIN =============

if __name__ == '__main__':
    print("\n" + "="*60)
    print("  HOSPITAL BILLING PROCESS MINING DASHBOARD")
    print("  Formal Methods Academic Project")
    print("="*60)
    print(f"\n  Starting server at http://localhost:5000")
    print(f"  OpenAI API: {'Configured' if Config.OPENAI_API_KEY else 'Not configured'}")
    print(f"  Max file size: {Config.MAX_CONTENT_LENGTH // (1024*1024)}MB")
    print("\n" + "="*60 + "\n")
    
    # Open browser automatically
    import webbrowser
    from threading import Timer
    
    def open_browser():
        if not os.environ.get("WERKZEUG_RUN_MAIN"):
            webbrowser.open_new('http://localhost:5000')

    Timer(1, open_browser).start()
    
    app.run(debug=Config.DEBUG, host='0.0.0.0', port=5000)

