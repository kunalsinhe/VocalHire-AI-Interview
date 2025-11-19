
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.urls import reverse
import json 
import uuid
import re

from .question_bank import question_bank 
import random 



from faster_whisper import WhisperModel
import os
from django.core.files.storage import FileSystemStorage


import google.generativeai as genai
import pyttsx3

from PyPDF2 import PdfReader
from docx import Document
from .forms import CustomUserCreationForm, CustomAuthenticationForm
from .models import InterviewSession, ConversationTurn

genai.configure(api_key=settings.GEMINI_API_KEY)

def sanitize_resume_text(text):
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
    text = re.sub(r'(\(?\d{3}\)?[\s.-]?)?\d{3}[\s.-]?\d{4}', '[PHONE]', text)
    return text


@csrf_exempt
def transcribe_audio_api(request):
    if request.method == 'POST' and request.FILES.get('audio'):
        audio_file = request.FILES['audio']
        
        fs = FileSystemStorage()
        filename = fs.save(audio_file.name, audio_file)
        filepath = fs.path(filename)

        try:
            model = WhisperModel("tiny", device="cpu", compute_type="int8")

            segments, info = model.transcribe(filepath, beam_size=5)

            transcribed_text = "".join(segment.text for segment in segments)
            
            os.remove(filepath)
            
            return JsonResponse({'status': 'success', 'text': transcribed_text})
        except Exception as e:
            if os.path.exists(filepath):
                os.remove(filepath)
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)



@csrf_exempt
def interview_turn_api(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user_message = data.get('message')
            session_id = data.get('session_id')
            
            session = InterviewSession.objects.get(pk=session_id)
            
            if user_message != "INTERVIEW_START":
                ConversationTurn.objects.create(session=session, speaker='user', text=user_message)

            role_questions = question_bank.get(session.job_role, [])
            sample_questions = random.sample(role_questions, min(len(role_questions), 3))
            question_prompt_part = "Here are some standard questions for this role you can ask: " + " | ".join(sample_questions)

            if user_message == "INTERVIEW_START":
                prompt = f"""
                You are Alex, an expert interviewer for the company VocalHire, conducting an interview for the role of {session.job_role}.
                Begin the interview now by introducing yourself and asking the candidate to tell you about themselves.
                """
            else:
                prompt = f"""
                You are Alex, an expert interviewer for the company VocalHire, conducting an interview for the role of {session.job_role}.
                The candidate's resume context is: {session.resume_text}
                
                {question_prompt_part}

                You should weave these standard questions into the conversation naturally. Do not ask them all at once. 
                Your main goal is to have a natural conversation based on the user's last answer and their resume.
                
                The user just said: "{user_message}"
                
                What is your next question? Keep your response concise and professional.
                """
            
            model = genai.GenerativeModel('gemini-2.5-flash')
            response = model.generate_content(prompt)
            ai_response_text = response.text
            
            ConversationTurn.objects.create(session=session, speaker='ai', text=ai_response_text)
            
            engine = pyttsx3.init()
            unique_filename = f"response_{session_id}_{uuid.uuid4()}.mp3"
            audio_file_path = settings.BASE_DIR / 'static' / 'audio' / unique_filename
            audio_file_path.parent.mkdir(parents=True, exist_ok=True)
            engine.save_to_file(ai_response_text, str(audio_file_path))
            engine.runAndWait()
            
            audio_url = f'/static/audio/{unique_filename}'
            
            return JsonResponse({
                'status': 'success',
                'ai_text': ai_response_text,
                'audio_url': audio_url
            })

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)




@login_required
def home(request):
    if request.method == 'POST':
        job_role = request.POST.get('job_role')
        duration = request.POST.get('interview_duration')
        interview_type = request.POST.get('interview_type')
        resume_file = request.FILES.get('resume_file')
        avatar_image = request.FILES.get('avatar_image')

        if not resume_file:
            return render(request, 'home.html', {'error': 'Please upload a resume file.'})

        raw_text = ""
        try:
            if resume_file.name.endswith('.pdf'):
                reader = PdfReader(resume_file)
                for page in reader.pages:
                    raw_text += page.extract_text()
            elif resume_file.name.endswith('.docx'):
                doc = Document(resume_file)
                for para in doc.paragraphs:
                    raw_text += para.text + "\n"
            else:
                return render(request, 'home.html', {'error': 'Unsupported file type. Please upload PDF or DOCX.'})

            sanitized_text = sanitize_resume_text(raw_text)

        except Exception as e:
            return render(request, 'home.html', {'error': f'Error reading file: {e}'})

        new_session = InterviewSession(
            user=request.user,
            job_role=job_role,
            interview_duration=duration,
            interview_type=interview_type,
            resume_text=sanitized_text,
            interviewer_avatar=avatar_image
        )
        new_session.save()
        
        interview_url = reverse('start_interview', args=[new_session.id])
        return redirect(f'{interview_url}?start=true')
    
    return render(request, 'home.html')

@login_required
def start_interview_page(request, session_id):
    try:
        session = InterviewSession.objects.get(pk=session_id, user=request.user)
    except InterviewSession.DoesNotExist:
        return redirect('home')
    return render(request, 'start_interview.html', {
        'session_id': session.id,
        'duration': session.interview_duration,
    })

def landing_page(request):
    return render(request, 'landing.html')

def about_page(request):
    return render(request, 'about.html')

def how_it_works_page(request):
    return render(request, 'how_it_works.html')

def contact_page(request):
    return render(request, 'contact.html')
    
def signup_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            from django.contrib.auth import login
            login(request, user)
            return redirect('home')
    else:
        form = CustomUserCreationForm()
    return render(request, 'signup.html', {'form': form})

def login_view(request):
    from django.contrib.auth import login
    if request.method == 'POST':
        form = CustomAuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('home')
    else:
        form = CustomAuthenticationForm()
    return render(request, 'login.html', {'form': form})

def logout_view(request):
    from django.contrib.auth import logout
    if request.method == 'POST':
        logout(request)
        return redirect('landing_page')
    




@csrf_exempt
@login_required
def analyze_interview_api(request, session_id):
    if request.method == 'POST':
        try:
            # 1. Retrieve the session and the full conversation transcript
            session = InterviewSession.objects.get(pk=session_id, user=request.user)
            turns = session.turns.all().order_by('timestamp')
            
            transcript = ""
            for turn in turns:
                speaker = "Candidate" if turn.speaker == 'user' else "Interviewer"
                transcript += f"{speaker}: {turn.text}\n"

            analysis_prompt = f"""
            You are an expert hiring manager and interview coach. Your task is to analyze the following interview transcript and provide a detailed, structured performance review.

            The interview was for the role of: {session.job_role}
            The interview type was: {session.interview_type}
            The candidate's resume summary is: {session.resume_text}

            ---
            INTERVIEW TRANSCRIPT:
            {transcript}
            ---

            Based on the transcript, please provide a detailed analysis. Respond ONLY with a JSON object in the following format. Do not include any text or markdown formatting before or after the JSON object.

            {{
              "overall_score": <an integer score out of 100>,
              "strengths": "<A paragraph summarizing the candidate's key strengths.>",
              "weaknesses": "<A paragraph summarizing the candidate's main areas for improvement.>",
              "topic_knowledge": "<A detailed assessment of the candidate's knowledge on the topics discussed.>",
              "confidence": "<An assessment of the candidate's confidence and delivery.>",
              "grammar_communication": "<An assessment of the candidate's grammar and communication skills.>",
              "suggestions": "<Bulleted list of specific, actionable suggestions for improvement. Use markdown for the list, like '- Suggestion 1\\n- Suggestion 2'>",
              "final_verdict": "<A short, conclusive statement, like 'Strong Hire', 'Hireable with some concerns', or 'Needs significant improvement.'>"
            }}
            """

            model = genai.GenerativeModel('gemini-2.5-flash')
            response = model.generate_content(analysis_prompt)
            
            cleaned_response_text = response.text.strip().replace('```json', '').replace('```', '')
            analysis_data = json.loads(cleaned_response_text)
            
            session.score = analysis_data.get('overall_score')
            session.strengths = analysis_data.get('strengths')
            session.weaknesses = analysis_data.get('weaknesses')
            session.topic_knowledge = analysis_data.get('topic_knowledge')
            session.confidence = analysis_data.get('confidence')
            session.grammar_communication = analysis_data.get('grammar_communication')
            session.suggestions = analysis_data.get('suggestions')
            session.final_verdict = analysis_data.get('final_verdict')
            session.save()

            return JsonResponse({'status': 'success', 'message': 'Analysis complete.'})

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
            
    return JsonResponse({'error': 'Invalid request method'}, status=405)




@login_required
def results_page(request, session_id):
    try:
        session = InterviewSession.objects.get(pk=session_id, user=request.user)
    except InterviewSession.DoesNotExist:
        return redirect('home') 
    return render(request, 'results.html', {'session': session})