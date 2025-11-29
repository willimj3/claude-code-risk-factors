"""
AI Risk-Factor Extractor
A Flask app that analyzes SEC filings to extract AI-related risk factors
"""

import os
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables from .env file
load_dotenv()

# Initialize Flask app
app = Flask(__name__)

# Configuration
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['ALLOWED_EXTENSIONS'] = {'txt'}

# Create uploads directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))


def allowed_file(filename):
    """
    Check if the uploaded file has an allowed extension
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def extract_risk_factors(text):
    """
    Call OpenAI API to extract AI-related risk factors from the text

    Args:
        text: The content of the SEC filing

    Returns:
        A list of dictionaries containing risk factors with title, summary, and confidence
    """
    try:
        # Create the prompt for the AI
        prompt = """
        You are an expert at analyzing SEC filings for AI-related risks.

        Analyze the following text and extract ALL mentions of AI-related risk factors.
        Look for risks related to:
        - Artificial Intelligence (AI)
        - Machine Learning (ML)
        - Algorithms
        - Automation
        - Generative AI
        - Large Language Models
        - Data privacy concerns related to AI
        - AI regulation and compliance

        For each risk factor you find, provide:
        1. A short title (5-10 words)
        2. A summary (2-3 sentences explaining the risk)
        3. A confidence score (high, medium, or low) indicating how clearly this is an AI-related risk

        Return your response as a JSON array with this structure:
        [
          {
            "title": "Risk factor title",
            "summary": "Detailed summary of the risk",
            "confidence": "high|medium|low"
          }
        ]

        If no AI-related risk factors are found, return an empty array: []

        TEXT TO ANALYZE:
        """ + text

        # Call OpenAI Chat Completions API
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Using gpt-4o-mini for cost efficiency
            messages=[
                {"role": "system", "content": "You are an expert financial analyst specializing in AI risk assessment in SEC filings."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,  # Lower temperature for more consistent analysis
            response_format={"type": "json_object"}  # Request JSON response
        )

        # Extract the response content
        result = response.choices[0].message.content

        # Parse the JSON response
        import json
        risk_factors = json.loads(result)

        # Handle case where the response might be wrapped in a key
        if isinstance(risk_factors, dict):
            # Look for common keys that might contain the array
            for key in ['risk_factors', 'risks', 'factors', 'results']:
                if key in risk_factors and isinstance(risk_factors[key], list):
                    return risk_factors[key]
            # If no array found, return empty list
            return []

        return risk_factors if isinstance(risk_factors, list) else []

    except Exception as e:
        # Log the error and return it to the user
        print(f"Error calling OpenAI API: {str(e)}")
        return {"error": f"Failed to analyze text: {str(e)}"}


@app.route('/')
def index():
    """
    Render the main page with the upload form
    """
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """
    Handle file upload and risk factor extraction
    """
    # Check if a file was submitted
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']

    # Check if a file was selected
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    # Validate file type
    if not allowed_file(file.filename):
        return jsonify({'error': 'Only .txt files are allowed'}), 400

    try:
        # Secure the filename and save the file
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # Read the file content
        with open(filepath, 'r', encoding='utf-8') as f:
            text = f.read()

        # Check if file is empty
        if not text.strip():
            return jsonify({'error': 'File is empty'}), 400

        # Extract risk factors using OpenAI
        risk_factors = extract_risk_factors(text)

        # Check if there was an error
        if isinstance(risk_factors, dict) and 'error' in risk_factors:
            return jsonify(risk_factors), 500

        # Return the results
        return jsonify({
            'success': True,
            'filename': filename,
            'risk_factors': risk_factors,
            'count': len(risk_factors)
        })

    except Exception as e:
        return jsonify({'error': f'Failed to process file: {str(e)}'}), 500


if __name__ == '__main__':
    # Run the Flask development server
    # Note: For production, use a WSGI server like gunicorn
    app.run(debug=True, host='0.0.0.0', port=5000)
