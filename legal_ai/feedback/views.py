from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Avg, Count
from .models import Feedback
from legal_ai.chat.models import Conversation

@login_required
def submit_feedback(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        feedback = request.POST.get('rating')
        comment = request.POST.get('comment', '')


@login_required
def feedback_stats(request):
    if not request.user.is_staff:
        return JsonResponse({'error': 'Permission denied'}, status=403)

    stats = Feedback.objects.aggregate(
        average_rating=Avg('rating'),
        total_feedbacks=Count('id')
    )

    rating_distribution = Feedback.objects.values('rating').annotate(
        count=Count('id')
    ).order_by('rating')

    return JsonResponse({
        'stats': stats,
        'distribution': list(rating_distribution)
    })

@login_required
def view_feedback(request):
    if not request.user.is_staff:
        return JsonResponse({'error': 'Permission denied'}, status=403)

    feedbacks = Feedback.objects.select_related('user', 'conversation').all()
    return render(request, 'feedback/view.html', {'feedbacks': feedbacks})
