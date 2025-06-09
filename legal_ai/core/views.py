from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required

def landing(request):
    if request.user.is_authenticated:
        return redirect('chat:chat')
    return render(request, 'core/landing.html')

@login_required
def home(request):
    return render(request, 'core/home.html')

def privacy_policy(request):
    return render(request, 'core/privacy.html')

def offer(request):
    return render(request, 'core/offer.html') 