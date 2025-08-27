from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Avg, Count
from .models import Feedback
from legal_ai.chat.models import Conversation

# @login_required
# def submit_feedback(request):
#     if request.method == 'POST':
#         conversation_id = request.POST.get('conversation_id')
#         rating = request.POST.get('rating')
#         comment = request.POST.get('comment', '')
#
#         try:
#             conversation = Conversation.objects.get(id=conversation_id, user=request.user)
#             feedback, created = Feedback.objects.update_or_create(
#                 user=request.user,
#                 conversation=conversation,
#                 defaults={
#                     'rating': rating,
#                     'comment': comment
#                 }
#             )
#             return JsonResponse({'status': 'success'})
#         except Conversation.DoesNotExist:
#             return JsonResponse({'error': 'Conversation not found'}, status=404)
#         except Exception as e:
#             return JsonResponse({'error': str(e)}, status=500)
#
#     return JsonResponse({'error': 'Invalid request method'}, status=405)

@login_required
def submit_feedback(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        feedback = request.POST.get('rating')
        comment = request.POST.get('comment', '')

        # try:
        #     feedback, created = Feedback.objects.update_or_create(
        #         user=request.user,
        #
        #         defaults={
        #             'rating': rating,
        #             'comment': comment
        #         }
        #     )
        #     return JsonResponse({'status': 'success'})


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
