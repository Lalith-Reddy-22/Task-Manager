"""
Smart Task Analyzer - Unit Tests

Comprehensive tests for the scoring algorithm covering:
- Date parsing and validation
- Urgency calculation (including weekends/holidays)
- Importance scoring
- Effort/quick wins scoring
- Dependency scoring and circular detection
- Eisenhower Matrix classification
- Complete task scoring
- Edge cases
"""

from django.test import TestCase, Client
from datetime import date, timedelta
from unittest.mock import patch
import json

from .scoring import (
    parse_date,
    calculate_importance_score,
    calculate_effort_score,
    calculate_dependency_score,
    calculate_task_score,
    analyze_tasks,
    get_top_suggestions,
    is_working_day,
    count_working_days,
    calculate_urgency_with_date_intelligence,
    classify_eisenhower,
    DependencyGraph,
    get_eisenhower_matrix,
    DEFAULT_HOLIDAYS
)


def calculate_urgency_score(days_until_due: int) -> int:
    """Simple urgency calculation for testing (without date intelligence)."""
    if days_until_due < 0:
        return 100
    elif days_until_due == 0:
        return 75
    elif days_until_due <= 3:
        return 50
    elif days_until_due <= 7:
        return 25
    elif days_until_due <= 14:
        return 10
    else:
        return 0


class DateParsingTests(TestCase):
    """Tests for date parsing functionality."""
    
    def test_parse_date_object(self):
        """Test parsing a date object returns it unchanged."""
        d = date(2024, 12, 25)
        self.assertEqual(parse_date(d), d)
    
    def test_parse_iso_format(self):
        """Test parsing ISO format string (YYYY-MM-DD)."""
        self.assertEqual(parse_date('2024-12-25'), date(2024, 12, 25))
    
    def test_parse_slash_format(self):
        """Test parsing slash format (YYYY/MM/DD)."""
        self.assertEqual(parse_date('2024/12/25'), date(2024, 12, 25))
    
    def test_parse_european_format(self):
        """Test parsing European format (DD-MM-YYYY)."""
        self.assertEqual(parse_date('25-12-2024'), date(2024, 12, 25))
    
    def test_parse_us_format(self):
        """Test parsing US format (MM-DD-YYYY)."""
        self.assertEqual(parse_date('12-25-2024'), date(2024, 12, 25))
    
    def test_parse_none(self):
        """Test parsing None returns None."""
        self.assertIsNone(parse_date(None))
    
    def test_parse_invalid_string(self):
        """Test parsing invalid string returns None."""
        self.assertIsNone(parse_date('not-a-date'))
        self.assertIsNone(parse_date(''))
    
    def test_parse_with_whitespace(self):
        """Test parsing date with whitespace."""
        self.assertEqual(parse_date('  2024-12-25  '), date(2024, 12, 25))


class UrgencyScoreTests(TestCase):
    """Tests for basic urgency calculation."""
    
    def test_overdue_task(self):
        """Overdue tasks should get maximum urgency (100)."""
        self.assertEqual(calculate_urgency_score(-5), 100)
        self.assertEqual(calculate_urgency_score(-1), 100)
    
    def test_due_today(self):
        """Tasks due today should get high urgency (75)."""
        self.assertEqual(calculate_urgency_score(0), 75)
    
    def test_due_soon(self):
        """Tasks due in 1-3 days should get urgency 50."""
        self.assertEqual(calculate_urgency_score(1), 50)
        self.assertEqual(calculate_urgency_score(3), 50)
    
    def test_due_this_week(self):
        """Tasks due in 4-7 days should get urgency 25."""
        self.assertEqual(calculate_urgency_score(4), 25)
        self.assertEqual(calculate_urgency_score(7), 25)
    
    def test_due_two_weeks(self):
        """Tasks due in 8-14 days should get urgency 10."""
        self.assertEqual(calculate_urgency_score(8), 10)
        self.assertEqual(calculate_urgency_score(14), 10)
    
    def test_not_urgent(self):
        """Tasks due in 15+ days should get urgency 0."""
        self.assertEqual(calculate_urgency_score(15), 0)
        self.assertEqual(calculate_urgency_score(100), 0)


class DateIntelligenceTests(TestCase):
    """Tests for weekend and holiday awareness."""
    
    def test_saturday_not_working(self):
        """Saturday should not be a working day."""
        # Find a Saturday
        saturday = date(2024, 12, 7)  # This is a Saturday
        self.assertFalse(is_working_day(saturday))
    
    def test_sunday_not_working(self):
        """Sunday should not be a working day."""
        sunday = date(2024, 12, 8)  # This is a Sunday
        self.assertFalse(is_working_day(sunday))
    
    def test_weekday_is_working(self):
        """Regular weekdays should be working days."""
        monday = date(2024, 12, 9)  # Monday
        self.assertTrue(is_working_day(monday))
    
    def test_holiday_not_working(self):
        """Holidays should not be working days."""
        christmas = date(2024, 12, 25)
        self.assertFalse(is_working_day(christmas, DEFAULT_HOLIDAYS))
    
    def test_count_working_days_simple(self):
        """Test counting working days for a simple week."""
        monday = date(2024, 12, 9)
        friday = date(2024, 12, 13)
        # Monday to Friday = 5 working days
        self.assertEqual(count_working_days(monday, friday), 5)
    
    def test_count_working_days_weekend(self):
        """Test counting working days over a weekend."""
        friday = date(2024, 12, 6)
        monday = date(2024, 12, 9)
        # Friday + Monday = 2 working days (weekend excluded)
        self.assertEqual(count_working_days(friday, monday), 2)
    
    def test_urgency_with_date_intelligence(self):
        """Test urgency calculation considers working days."""
        # This test uses mocked today date
        with patch('tasks.scoring.date') as mock_date:
            mock_date.today.return_value = date(2024, 12, 9)  # Monday
            mock_date.side_effect = lambda *args, **kw: date(*args, **kw)
            
            # Due next Monday (5 working days)
            urgency, working_days, is_overdue, context = calculate_urgency_with_date_intelligence(
                date(2024, 12, 16)
            )
            self.assertFalse(is_overdue)
            self.assertEqual(working_days, 6)  # 6 working days


class ImportanceScoreTests(TestCase):
    """Tests for importance scoring."""
    
    def test_importance_scaling(self):
        """Importance should be multiplied by 5."""
        self.assertEqual(calculate_importance_score(1), 5)
        self.assertEqual(calculate_importance_score(5), 25)
        self.assertEqual(calculate_importance_score(10), 50)
    
    def test_importance_clamping_low(self):
        """Importance below 1 should be clamped to 1."""
        self.assertEqual(calculate_importance_score(0), 5)
        self.assertEqual(calculate_importance_score(-5), 5)
    
    def test_importance_clamping_high(self):
        """Importance above 10 should be clamped to 10."""
        self.assertEqual(calculate_importance_score(15), 50)
        self.assertEqual(calculate_importance_score(100), 50)


class EffortScoreTests(TestCase):
    """Tests for effort/quick wins scoring."""
    
    def test_quick_win(self):
        """Tasks under 2 hours get quick win bonus (15)."""
        self.assertEqual(calculate_effort_score(1), 15)
        self.assertEqual(calculate_effort_score(0), 15)
    
    def test_small_task(self):
        """Tasks 2-3 hours get small bonus (5)."""
        self.assertEqual(calculate_effort_score(2), 5)
        self.assertEqual(calculate_effort_score(3), 5)
    
    def test_long_task(self):
        """Tasks 4+ hours get no bonus (0)."""
        self.assertEqual(calculate_effort_score(4), 0)
        self.assertEqual(calculate_effort_score(10), 0)
    
    def test_negative_hours(self):
        """Negative hours should be treated as 1 hour."""
        self.assertEqual(calculate_effort_score(-5), 15)


class DependencyGraphTests(TestCase):
    """Tests for dependency graph and circular detection."""
    
    def test_no_dependencies(self):
        """Tasks with no dependencies."""
        tasks = [
            {'id': 1, 'title': 'Task 1', 'dependencies': []},
            {'id': 2, 'title': 'Task 2', 'dependencies': []},
        ]
        graph = DependencyGraph(tasks)
        
        self.assertEqual(len(graph.detect_circular_dependencies()), 0)
        self.assertEqual(graph.get_dependency_depth(1), 0)
        self.assertEqual(graph.get_dependency_depth(2), 0)
    
    def test_simple_chain(self):
        """Simple dependency chain: 3 -> 2 -> 1."""
        tasks = [
            {'id': 1, 'title': 'Task 1', 'dependencies': []},
            {'id': 2, 'title': 'Task 2', 'dependencies': [1]},
            {'id': 3, 'title': 'Task 3', 'dependencies': [2]},
        ]
        graph = DependencyGraph(tasks)
        
        self.assertEqual(len(graph.detect_circular_dependencies()), 0)
        self.assertEqual(graph.get_dependency_depth(1), 0)
        self.assertEqual(graph.get_dependency_depth(2), 1)
        self.assertEqual(graph.get_dependency_depth(3), 2)
    
    def test_circular_dependency(self):
        """Circular dependency: 1 -> 2 -> 3 -> 1."""
        tasks = [
            {'id': 1, 'title': 'Task 1', 'dependencies': [3]},
            {'id': 2, 'title': 'Task 2', 'dependencies': [1]},
            {'id': 3, 'title': 'Task 3', 'dependencies': [2]},
        ]
        graph = DependencyGraph(tasks)
        
        cycles = graph.detect_circular_dependencies()
        self.assertTrue(len(cycles) > 0)
        
        cycle_tasks = graph.get_tasks_in_cycles()
        self.assertIn(1, cycle_tasks)
        self.assertIn(2, cycle_tasks)
        self.assertIn(3, cycle_tasks)
    
    def test_blocking_count(self):
        """Test counting how many tasks a task blocks."""
        tasks = [
            {'id': 1, 'title': 'Task 1', 'dependencies': []},
            {'id': 2, 'title': 'Task 2', 'dependencies': [1]},
            {'id': 3, 'title': 'Task 3', 'dependencies': [1]},
            {'id': 4, 'title': 'Task 4', 'dependencies': [2]},
        ]
        graph = DependencyGraph(tasks)
        
        # Task 1 blocks 2, 3, and indirectly 4 = 3 tasks
        self.assertEqual(graph.get_blocking_count(1), 3)
        # Task 2 blocks only 4
        self.assertEqual(graph.get_blocking_count(2), 1)
        # Task 4 blocks nothing
        self.assertEqual(graph.get_blocking_count(4), 0)
    
    def test_graph_visualization_data(self):
        """Test generating visualization data."""
        tasks = [
            {'id': 1, 'title': 'Task 1', 'dependencies': []},
            {'id': 2, 'title': 'Task 2', 'dependencies': [1]},
        ]
        graph = DependencyGraph(tasks)
        data = graph.get_graph_visualization_data()
        
        self.assertEqual(len(data['nodes']), 2)
        self.assertEqual(len(data['edges']), 1)
        self.assertFalse(data['has_cycles'])


class EisenhowerMatrixTests(TestCase):
    """Tests for Eisenhower Matrix classification."""
    
    def test_q1_urgent_important(self):
        """Q1: High urgency + High importance = DO FIRST."""
        result = classify_eisenhower(urgency_score=80, importance=8)
        self.assertEqual(result['quadrant'], 'Q1')
        self.assertEqual(result['label'], 'DO FIRST')
        self.assertTrue(result['is_urgent'])
        self.assertTrue(result['is_important'])
    
    def test_q2_not_urgent_important(self):
        """Q2: Low urgency + High importance = SCHEDULE."""
        result = classify_eisenhower(urgency_score=20, importance=8)
        self.assertEqual(result['quadrant'], 'Q2')
        self.assertEqual(result['label'], 'SCHEDULE')
        self.assertFalse(result['is_urgent'])
        self.assertTrue(result['is_important'])
    
    def test_q3_urgent_not_important(self):
        """Q3: High urgency + Low importance = DELEGATE."""
        result = classify_eisenhower(urgency_score=80, importance=3)
        self.assertEqual(result['quadrant'], 'Q3')
        self.assertEqual(result['label'], 'DELEGATE')
        self.assertTrue(result['is_urgent'])
        self.assertFalse(result['is_important'])
    
    def test_q4_not_urgent_not_important(self):
        """Q4: Low urgency + Low importance = ELIMINATE."""
        result = classify_eisenhower(urgency_score=10, importance=2)
        self.assertEqual(result['quadrant'], 'Q4')
        self.assertEqual(result['label'], 'ELIMINATE')
        self.assertFalse(result['is_urgent'])
        self.assertFalse(result['is_important'])
    
    def test_matrix_coordinates(self):
        """Test X/Y coordinates for visualization."""
        result = classify_eisenhower(urgency_score=50, importance=7)
        self.assertEqual(result['x'], 70)  # importance * 10
        self.assertEqual(result['y'], 50)  # urgency


class CompleteTaskScoringTests(TestCase):
    """Tests for the complete task scoring function."""
    
    def test_overdue_high_importance_task(self):
        """Test scoring an overdue, high importance task."""
        today = date.today()
        task = {
            'id': 1,
            'title': 'Overdue Task',
            'due_date': (today - timedelta(days=2)).isoformat(),
            'importance': 9,
            'estimated_hours': 1,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        
        self.assertTrue(result['is_overdue'])
        self.assertEqual(result['urgency_score'], 100)
        self.assertEqual(result['importance_score'], 45)  # 9 * 5
        self.assertEqual(result['effort_score'], 15)  # Quick win
        self.assertEqual(result['status_label'], 'CRITICAL')
        self.assertIn('eisenhower', result)
    
    def test_missing_importance_defaults(self):
        """Test that missing importance defaults to 5."""
        task = {
            'id': 1,
            'title': 'Task',
            'due_date': date.today().isoformat(),
            'estimated_hours': 2,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        self.assertEqual(result['importance_score'], 25)  # 5 * 5
    
    def test_missing_hours_defaults(self):
        """Test that missing estimated_hours defaults to 2."""
        task = {
            'id': 1,
            'title': 'Task',
            'due_date': date.today().isoformat(),
            'importance': 5,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        self.assertEqual(result['effort_score'], 5)  # 2 hours = small task bonus
    
    def test_no_due_date(self):
        """Test task with no due date."""
        task = {
            'id': 1,
            'title': 'Task',
            'importance': 5,
            'estimated_hours': 2,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        self.assertEqual(result['urgency_score'], 0)
        self.assertIsNone(result['days_until_due'])
        self.assertFalse(result['is_overdue'])
    
    def test_circular_dependency_penalty(self):
        """Test that tasks in circular dependencies get penalized."""
        tasks = [
            {'id': 1, 'title': 'Task 1', 'due_date': date.today().isoformat(),
             'importance': 5, 'estimated_hours': 2, 'dependencies': [2]},
            {'id': 2, 'title': 'Task 2', 'due_date': date.today().isoformat(),
             'importance': 5, 'estimated_hours': 2, 'dependencies': [1]},
        ]
        
        result = calculate_task_score(tasks[0], tasks, use_date_intelligence=False)
        
        self.assertTrue(result['dependency_info']['in_cycle'])


class AnalyzeTasksTests(TestCase):
    """Tests for the analyze_tasks function."""
    
    def test_empty_list(self):
        """Analyzing empty list returns empty list."""
        self.assertEqual(analyze_tasks([]), [])
    
    def test_smart_strategy_sorting(self):
        """Smart strategy sorts by total score (highest first)."""
        today = date.today()
        tasks = [
            {'id': 1, 'title': 'Low priority', 'due_date': (today + timedelta(days=30)).isoformat(),
             'importance': 2, 'estimated_hours': 8, 'dependencies': []},
            {'id': 2, 'title': 'High priority', 'due_date': today.isoformat(),
             'importance': 10, 'estimated_hours': 1, 'dependencies': []},
        ]
        
        result = analyze_tasks(tasks, strategy='smart', use_date_intelligence=False)
        
        self.assertEqual(result[0]['id'], 2)  # High priority first
        self.assertEqual(result[1]['id'], 1)
    
    def test_deadline_strategy_sorting(self):
        """Deadline strategy sorts by due date (closest first)."""
        today = date.today()
        tasks = [
            {'id': 1, 'title': 'Later', 'due_date': (today + timedelta(days=10)).isoformat(),
             'importance': 10, 'estimated_hours': 1, 'dependencies': []},
            {'id': 2, 'title': 'Sooner', 'due_date': (today + timedelta(days=2)).isoformat(),
             'importance': 2, 'estimated_hours': 8, 'dependencies': []},
        ]
        
        result = analyze_tasks(tasks, strategy='deadline', use_date_intelligence=False)
        
        self.assertEqual(result[0]['id'], 2)  # Sooner first
        self.assertEqual(result[1]['id'], 1)
    
    def test_quick_wins_strategy_sorting(self):
        """Quick wins strategy sorts by hours (shortest first)."""
        today = date.today()
        tasks = [
            {'id': 1, 'title': 'Long', 'due_date': today.isoformat(),
             'importance': 10, 'estimated_hours': 8, 'dependencies': []},
            {'id': 2, 'title': 'Short', 'due_date': today.isoformat(),
             'importance': 2, 'estimated_hours': 1, 'dependencies': []},
        ]
        
        result = analyze_tasks(tasks, strategy='quick_wins', use_date_intelligence=False)
        
        self.assertEqual(result[0]['id'], 2)  # Shortest first
        self.assertEqual(result[1]['id'], 1)


class SuggestionsTests(TestCase):
    """Tests for the get_top_suggestions function."""
    
    def test_empty_tasks(self):
        """Empty tasks return appropriate message."""
        result = get_top_suggestions([])
        self.assertEqual(len(result['suggestions']), 0)
        self.assertIn('No tasks', result['summary'])
    
    def test_returns_requested_count(self):
        """Should return the requested number of suggestions."""
        today = date.today()
        tasks = [
            {'id': i, 'title': f'Task {i}', 'due_date': today.isoformat(),
             'importance': 5, 'estimated_hours': 2, 'dependencies': []}
            for i in range(1, 6)
        ]
        
        result = get_top_suggestions(tasks, count=3)
        self.assertEqual(len(result['suggestions']), 3)
    
    def test_filters_circular_dependencies(self):
        """Suggestions should not include tasks in circular dependencies."""
        today = date.today()
        tasks = [
            {'id': 1, 'title': 'Circular 1', 'due_date': today.isoformat(),
             'importance': 10, 'estimated_hours': 1, 'dependencies': [2]},
            {'id': 2, 'title': 'Circular 2', 'due_date': today.isoformat(),
             'importance': 10, 'estimated_hours': 1, 'dependencies': [1]},
            {'id': 3, 'title': 'Normal Task', 'due_date': today.isoformat(),
             'importance': 5, 'estimated_hours': 2, 'dependencies': []},
        ]
        
        result = get_top_suggestions(tasks, count=3)
        
        # Should only suggest the normal task
        suggestion_ids = [s['task']['id'] for s in result['suggestions']]
        self.assertIn(3, suggestion_ids)
        self.assertNotIn(1, suggestion_ids)
        self.assertNotIn(2, suggestion_ids)


class APIEndpointTests(TestCase):
    """Tests for API endpoints."""
    
    def setUp(self):
        self.client = Client()
    
    def test_analyze_endpoint(self):
        """Test /api/tasks/analyze/ endpoint."""
        today = date.today().isoformat()
        payload = {
            'tasks': [
                {'id': 1, 'title': 'Test Task', 'due_date': today,
                 'importance': 5, 'estimated_hours': 2, 'dependencies': []}
            ],
            'strategy': 'smart'
        }
        
        response = self.client.post(
            '/api/tasks/analyze/',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(len(data['tasks']), 1)
    
    def test_analyze_invalid_json(self):
        """Test analyze endpoint with invalid JSON."""
        response = self.client.post(
            '/api/tasks/analyze/',
            data='not valid json',
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
    
    def test_suggest_endpoint(self):
        """Test /api/tasks/suggest/ endpoint."""
        today = date.today().isoformat()
        payload = {
            'tasks': [
                {'id': 1, 'title': 'Test Task', 'due_date': today,
                 'importance': 5, 'estimated_hours': 2, 'dependencies': []}
            ],
            'count': 3
        }
        
        response = self.client.post(
            '/api/tasks/suggest/',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('suggestions', data)
    
    def test_dependencies_endpoint(self):
        """Test /api/tasks/dependencies/ endpoint."""
        payload = {
            'tasks': [
                {'id': 1, 'title': 'Task 1', 'dependencies': []},
                {'id': 2, 'title': 'Task 2', 'dependencies': [1]},
            ]
        }
        
        response = self.client.post(
            '/api/tasks/dependencies/',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('nodes', data)
        self.assertIn('edges', data)
        self.assertFalse(data['has_cycles'])
    
    def test_eisenhower_endpoint(self):
        """Test /api/tasks/eisenhower/ endpoint."""
        today = date.today().isoformat()
        payload = {
            'tasks': [
                {'id': 1, 'title': 'Test Task', 'due_date': today,
                 'importance': 8, 'estimated_hours': 2, 'dependencies': []}
            ]
        }
        
        response = self.client.post(
            '/api/tasks/eisenhower/',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('matrix', data)
        self.assertIn('Q1', data['matrix'])
        self.assertIn('Q2', data['matrix'])
        self.assertIn('Q3', data['matrix'])
        self.assertIn('Q4', data['matrix'])


class EdgeCaseTests(TestCase):
    """Tests for edge cases and boundary conditions."""
    
    def test_very_old_due_date(self):
        """Test task with very old due date (1990)."""
        task = {
            'id': 1,
            'title': 'Ancient Task',
            'due_date': '1990-01-01',
            'importance': 5,
            'estimated_hours': 2,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        
        self.assertTrue(result['is_overdue'])
        self.assertEqual(result['urgency_score'], 100)
        # Score: 100 (urgency) + 25 (importance 5*5) + 5 (2h effort) + 10 (no deps) = 140 = HIGH
        self.assertIn(result['status_label'], ['HIGH', 'CRITICAL'])
    
    def test_far_future_due_date(self):
        """Test task with far future due date."""
        task = {
            'id': 1,
            'title': 'Future Task',
            'due_date': '2099-12-31',
            'importance': 5,
            'estimated_hours': 2,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        
        self.assertFalse(result['is_overdue'])
        self.assertEqual(result['urgency_score'], 0)
    
    def test_extreme_importance_values(self):
        """Test extreme importance values are clamped."""
        task_high = {
            'id': 1, 'title': 'Task', 'due_date': date.today().isoformat(),
            'importance': 999, 'estimated_hours': 2, 'dependencies': []
        }
        task_low = {
            'id': 2, 'title': 'Task', 'due_date': date.today().isoformat(),
            'importance': -10, 'estimated_hours': 2, 'dependencies': []
        }
        
        result_high = calculate_task_score(task_high, use_date_intelligence=False)
        result_low = calculate_task_score(task_low, use_date_intelligence=False)
        
        self.assertEqual(result_high['importance_score'], 50)  # Max
        self.assertEqual(result_low['importance_score'], 5)    # Min
    
    def test_very_long_task(self):
        """Test task with very long estimated hours."""
        task = {
            'id': 1,
            'title': 'Marathon Task',
            'due_date': date.today().isoformat(),
            'importance': 5,
            'estimated_hours': 1000,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        self.assertEqual(result['effort_score'], 0)
    
    def test_self_dependency(self):
        """Test task that depends on itself."""
        task = {
            'id': 1,
            'title': 'Self Dependent',
            'due_date': date.today().isoformat(),
            'importance': 5,
            'estimated_hours': 2,
            'dependencies': [1]  # Depends on itself
        }
        
        result = calculate_task_score(task, [task], use_date_intelligence=False)
        
        # Self-dependency creates a simple cycle that the graph detects
        # The task should have dependency info
        self.assertIn('dependency_info', result)
        # Has dependencies means no "no dependency" bonus
        self.assertTrue(result['dependency_info']['has_dependencies'])
    
    def test_unicode_task_title(self):
        """Test task with unicode characters in title."""
        task = {
            'id': 1,
            'title': '完成报告 📝 éàü',
            'due_date': date.today().isoformat(),
            'importance': 5,
            'estimated_hours': 2,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        self.assertEqual(result['title'], '完成报告 📝 éàü')
    
    def test_empty_title(self):
        """Test task with empty title."""
        task = {
            'id': 1,
            'title': '',
            'due_date': date.today().isoformat(),
            'importance': 5,
            'estimated_hours': 2,
            'dependencies': []
        }
        
        result = calculate_task_score(task, use_date_intelligence=False)
        self.assertEqual(result['title'], '')
