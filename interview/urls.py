
from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing_page, name='landing_page'),
    path('home/', views.home, name='home'),
    
    path('about/', views.about_page, name='about'),
    path('how-it-works/', views.how_it_works_page, name='how_it_works'),
    path('contact/', views.contact_page, name='contact'),

    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    path('interview/<int:session_id>/', views.start_interview_page, name='start_interview'),
    path('api/interview-turn/', views.interview_turn_api, name='interview_turn_api'),
    path('api/transcribe/', views.transcribe_audio_api, name='transcribe_api'),

    path('results/<int:session_id>/', views.results_page, name='results'),
    path('api/analyze-interview/<int:session_id>/', views.analyze_interview_api, name='analyze_interview_api'),
    
]