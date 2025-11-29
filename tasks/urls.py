from django.urls import path
from .views import (
    AnalyzeTasksView, 
    SuggestTasksView,
    DependencyGraphView,
    EisenhowerMatrixView,
    FeedbackView
)

app_name = 'tasks'

urlpatterns = [
    path('analyze/', AnalyzeTasksView.as_view(), name='analyze'),
    path('suggest/', SuggestTasksView.as_view(), name='suggest'),
    path('dependencies/', DependencyGraphView.as_view(), name='dependencies'),
    path('eisenhower/', EisenhowerMatrixView.as_view(), name='eisenhower'),
    path('feedback/', FeedbackView.as_view(), name='feedback'),
]
