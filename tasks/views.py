"""
Smart Task Analyzer - API Views

This module provides REST API endpoints for task analysis:
    - /api/tasks/analyze/ - Analyze and sort tasks by priority
    - /api/tasks/suggest/ - Get top 3 task suggestions with explanations
    - /api/tasks/dependencies/ - Get dependency graph visualization
    - /api/tasks/eisenhower/ - Get Eisenhower Matrix view
    - /api/tasks/feedback/ - Submit feedback for learning system
"""

import json
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .scoring import (
    analyze_tasks, 
    get_top_suggestions, 
    get_dependency_graph,
    get_eisenhower_matrix,
    record_feedback,
    get_current_weights,
    reset_learning
)


@method_decorator(csrf_exempt, name='dispatch')
class AnalyzeTasksView(View):
    """
    API endpoint to analyze and prioritize a list of tasks.
    
    POST /api/tasks/analyze/
    
    Request Body:
        {
            "tasks": [...],
            "strategy": "smart",  // smart, deadline, importance, quick_wins, eisenhower
            "use_date_intelligence": true,  // Consider weekends/holidays
            "use_learning": true  // Apply learned weights
        }
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            if isinstance(data, list):
                tasks = data
                strategy = 'smart'
                use_date_intelligence = True
                use_learning = True
            else:
                tasks = data.get('tasks', [])
                strategy = data.get('strategy', 'smart')
                use_date_intelligence = data.get('use_date_intelligence', True)
                use_learning = data.get('use_learning', True)
            
            if not isinstance(tasks, list):
                return JsonResponse({
                    'success': False,
                    'error': 'Tasks must be provided as a list/array.'
                }, status=400)
            
            valid_strategies = ['smart', 'deadline', 'importance', 'quick_wins', 'eisenhower']
            if strategy not in valid_strategies:
                strategy = 'smart'
            
            sorted_tasks = analyze_tasks(tasks, strategy, use_date_intelligence, use_learning)
            
            return JsonResponse({
                'success': True,
                'tasks': sorted_tasks,
                'strategy': strategy,
                'count': len(sorted_tasks),
                'learning_weights': get_current_weights()
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON format. Please check your input.'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'An error occurred: {str(e)}'
            }, status=500)
    
    def get(self, request):
        return JsonResponse({
            'endpoint': '/api/tasks/analyze/',
            'method': 'POST',
            'description': 'Analyze and prioritize a list of tasks.',
            'strategies': ['smart', 'deadline', 'importance', 'quick_wins', 'eisenhower']
        })


@method_decorator(csrf_exempt, name='dispatch')
class SuggestTasksView(View):
    """API endpoint to get top task suggestions with explanations."""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            if isinstance(data, list):
                tasks = data
                count = 3
            else:
                tasks = data.get('tasks', [])
                count = data.get('count', 3)
            
            if not isinstance(tasks, list):
                return JsonResponse({
                    'success': False,
                    'error': 'Tasks must be provided as a list/array.'
                }, status=400)
            
            count = max(1, min(10, int(count)))
            result = get_top_suggestions(tasks, count)
            
            return JsonResponse({
                'success': True,
                **result
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON format. Please check your input.'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'An error occurred: {str(e)}'
            }, status=500)
    
    def get(self, request):
        return JsonResponse({
            'endpoint': '/api/tasks/suggest/',
            'method': 'POST',
            'description': 'Get top task suggestions with explanations.'
        })


@method_decorator(csrf_exempt, name='dispatch')
class DependencyGraphView(View):
    """
    API endpoint to get dependency graph visualization data.
    
    POST /api/tasks/dependencies/
    
    Returns:
        {
            "success": true,
            "nodes": [...],
            "edges": [...],
            "cycles": [...],
            "has_cycles": bool
        }
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            if isinstance(data, list):
                tasks = data
            else:
                tasks = data.get('tasks', [])
            
            if not isinstance(tasks, list):
                return JsonResponse({
                    'success': False,
                    'error': 'Tasks must be provided as a list/array.'
                }, status=400)
            
            graph_data = get_dependency_graph(tasks)
            
            return JsonResponse({
                'success': True,
                **graph_data
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON format.'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'An error occurred: {str(e)}'
            }, status=500)
    
    def get(self, request):
        return JsonResponse({
            'endpoint': '/api/tasks/dependencies/',
            'method': 'POST',
            'description': 'Get dependency graph visualization data with circular dependency detection.'
        })


@method_decorator(csrf_exempt, name='dispatch')
class EisenhowerMatrixView(View):
    """
    API endpoint to get Eisenhower Matrix classification.
    
    POST /api/tasks/eisenhower/
    
    Returns tasks organized into 4 quadrants:
        - Q1: Urgent & Important (DO FIRST)
        - Q2: Not Urgent & Important (SCHEDULE)
        - Q3: Urgent & Not Important (DELEGATE)
        - Q4: Not Urgent & Not Important (ELIMINATE)
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            if isinstance(data, list):
                tasks = data
            else:
                tasks = data.get('tasks', [])
            
            if not isinstance(tasks, list):
                return JsonResponse({
                    'success': False,
                    'error': 'Tasks must be provided as a list/array.'
                }, status=400)
            
            matrix = get_eisenhower_matrix(tasks)
            
            return JsonResponse({
                'success': True,
                'matrix': matrix
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON format.'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'An error occurred: {str(e)}'
            }, status=500)
    
    def get(self, request):
        return JsonResponse({
            'endpoint': '/api/tasks/eisenhower/',
            'method': 'POST',
            'description': 'Get Eisenhower Matrix classification for tasks.'
        })


@method_decorator(csrf_exempt, name='dispatch')
class FeedbackView(View):
    """
    API endpoint for the learning system.
    
    POST /api/tasks/feedback/
    
    Request Body:
        {
            "task": {...task data...},
            "was_helpful": true/false,
            "type": "suggestion"  // Optional: suggestion, priority, etc.
        }
    
    DELETE /api/tasks/feedback/
        Resets the learning system to default weights.
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            task = data.get('task', {})
            was_helpful = data.get('was_helpful', True)
            feedback_type = data.get('type', 'suggestion')
            
            if not task:
                return JsonResponse({
                    'success': False,
                    'error': 'Task data is required.'
                }, status=400)
            
            new_weights = record_feedback(task, was_helpful, feedback_type)
            
            return JsonResponse({
                'success': True,
                'message': 'Feedback recorded successfully.',
                'new_weights': new_weights
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON format.'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'An error occurred: {str(e)}'
            }, status=500)
    
    def delete(self, request):
        try:
            weights = reset_learning()
            return JsonResponse({
                'success': True,
                'message': 'Learning system reset to defaults.',
                'weights': weights
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'An error occurred: {str(e)}'
            }, status=500)
    
    def get(self, request):
        return JsonResponse({
            'endpoint': '/api/tasks/feedback/',
            'method': 'POST/DELETE',
            'description': 'Submit feedback to improve suggestions or reset learning.',
            'current_weights': get_current_weights()
        })
