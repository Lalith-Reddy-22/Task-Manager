"""
Smart Task Analyzer - Scoring Algorithm

This module contains the intelligence behind task prioritization.
The algorithm considers multiple factors to calculate a priority score:

SCORING PHILOSOPHY:
-------------------
1. URGENCY (Weight: 40%) - Time-sensitive tasks get highest priority
   - Overdue tasks: Maximum urgency boost (+100 points)
   - Due within 3 days: High urgency (+50 points)
   - Due within 7 days: Medium urgency (+25 points)
   
2. IMPORTANCE (Weight: 30%) - User-defined priority matters
   - Multiplied by 5 to give it significant weight (max +50 points)
   
3. EFFORT/QUICK WINS (Weight: 20%) - Small tasks get bonus
   - Tasks under 2 hours: Quick win bonus (+15 points)
   - Tasks under 4 hours: Small bonus (+5 points)
   
4. DEPENDENCIES (Weight: 10%) - Blocking tasks priority
   - Tasks that block others should be done first
   - Independent tasks get slight bonus

5. DATE INTELLIGENCE - Considers weekends/holidays
   - Adjusts working days calculation
   - Boosts urgency for tasks due after non-working days

6. LEARNING SYSTEM - User feedback adjusts weights
   - Positive feedback increases similar task scores
   - Negative feedback decreases similar task scores

The final score ranges from ~0 to ~200+, with higher being more urgent.
"""

from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional, Set, Tuple
from collections import defaultdict
import json
import os

# ===========================================
# Date Intelligence - Weekends & Holidays
# ===========================================

# Default holidays (US holidays for 2024-2025)
DEFAULT_HOLIDAYS = {
    # 2024
    date(2024, 1, 1),   # New Year's Day
    date(2024, 1, 15),  # MLK Day
    date(2024, 2, 19),  # Presidents Day
    date(2024, 5, 27),  # Memorial Day
    date(2024, 7, 4),   # Independence Day
    date(2024, 9, 2),   # Labor Day
    date(2024, 10, 14), # Columbus Day
    date(2024, 11, 11), # Veterans Day
    date(2024, 11, 28), # Thanksgiving
    date(2024, 12, 25), # Christmas
    # 2025
    date(2025, 1, 1),   # New Year's Day
    date(2025, 1, 20),  # MLK Day
    date(2025, 2, 17),  # Presidents Day
    date(2025, 5, 26),  # Memorial Day
    date(2025, 7, 4),   # Independence Day
    date(2025, 9, 1),   # Labor Day
    date(2025, 10, 13), # Columbus Day
    date(2025, 11, 11), # Veterans Day
    date(2025, 11, 27), # Thanksgiving
    date(2025, 12, 25), # Christmas
}


def is_working_day(d: date, holidays: Set[date] = None) -> bool:
    """Check if a date is a working day (not weekend or holiday)."""
    if holidays is None:
        holidays = DEFAULT_HOLIDAYS
    # Weekend check (Saturday=5, Sunday=6)
    if d.weekday() >= 5:
        return False
    # Holiday check
    if d in holidays:
        return False
    return True


def count_working_days(start_date: date, end_date: date, holidays: Set[date] = None) -> int:
    """
    Count working days between two dates.
    Excludes weekends and holidays.
    """
    if holidays is None:
        holidays = DEFAULT_HOLIDAYS
    
    if start_date > end_date:
        return -count_working_days(end_date, start_date, holidays)
    
    working_days = 0
    current = start_date
    while current <= end_date:
        if is_working_day(current, holidays):
            working_days += 1
        current += timedelta(days=1)
    
    return working_days


def get_next_working_day(d: date, holidays: Set[date] = None) -> date:
    """Get the next working day after a given date."""
    if holidays is None:
        holidays = DEFAULT_HOLIDAYS
    
    next_day = d + timedelta(days=1)
    while not is_working_day(next_day, holidays):
        next_day += timedelta(days=1)
    return next_day


def calculate_urgency_with_date_intelligence(due_date: date, holidays: Set[date] = None) -> Tuple[int, int, bool, str]:
    """
    Calculate urgency score considering weekends and holidays.
    
    Returns:
        Tuple of (urgency_score, working_days_until_due, is_overdue, date_context)
    """
    if holidays is None:
        holidays = DEFAULT_HOLIDAYS
    
    today = date.today()
    calendar_days = (due_date - today).days
    working_days = count_working_days(today, due_date, holidays)
    is_overdue = calendar_days < 0
    
    # Generate context about date
    date_context = ""
    if is_overdue:
        date_context = f"Overdue by {abs(calendar_days)} calendar days"
    elif calendar_days == 0:
        date_context = "Due today"
    else:
        # Check if due date falls on weekend/holiday
        if not is_working_day(due_date, holidays):
            next_working = get_next_working_day(due_date, holidays)
            date_context = f"Due on non-working day (next working day: {next_working.strftime('%A, %b %d')})"
        elif working_days < calendar_days:
            date_context = f"{working_days} working days ({calendar_days} calendar days)"
        else:
            date_context = f"{calendar_days} days remaining"
    
    # Calculate urgency based on WORKING days, not calendar days
    if is_overdue:
        urgency_score = 100  # OVERDUE - Maximum urgency
    elif working_days == 0:
        urgency_score = 75   # Due TODAY (working day)
    elif working_days <= 2:
        urgency_score = 60   # Due within 2 working days - higher than before!
    elif working_days <= 5:
        urgency_score = 40   # Due this work week
    elif working_days <= 10:
        urgency_score = 20   # Due within 2 work weeks
    else:
        urgency_score = 0    # Plenty of time
    
    # Bonus urgency if task is due right after a long weekend
    if not is_overdue and calendar_days > 0:
        # Check how many non-working days are between now and due date
        non_working = calendar_days - working_days
        if non_working >= 2 and working_days <= 3:
            # Due soon after weekend/holiday - add urgency
            urgency_score += 10
            date_context += " ⚠️ Due after break!"
    
    return urgency_score, working_days, is_overdue, date_context


# ===========================================
# Dependency Graph & Circular Detection
# ===========================================

class DependencyGraph:
    """
    Graph structure to analyze task dependencies.
    Detects circular dependencies and calculates dependency depth.
    """
    
    def __init__(self, tasks: List[Dict[str, Any]]):
        self.tasks = {t.get('id'): t for t in tasks if t.get('id')}
        self.graph = defaultdict(list)  # task_id -> list of tasks it depends on
        self.reverse_graph = defaultdict(list)  # task_id -> list of tasks that depend on it
        self._build_graph()
    
    def _build_graph(self):
        """Build the dependency graph from tasks."""
        for task_id, task in self.tasks.items():
            dependencies = task.get('dependencies', [])
            for dep_id in dependencies:
                self.graph[task_id].append(dep_id)
                self.reverse_graph[dep_id].append(task_id)
    
    def detect_circular_dependencies(self) -> List[List[Any]]:
        """
        Detect all circular dependencies in the graph.
        Returns a list of cycles, where each cycle is a list of task IDs.
        """
        cycles = []
        visited = set()
        rec_stack = set()
        
        def dfs(node, path):
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for neighbor in self.graph.get(node, []):
                if neighbor not in visited:
                    cycle = dfs(neighbor, path.copy())
                    if cycle:
                        cycles.append(cycle)
                elif neighbor in rec_stack:
                    # Found a cycle
                    cycle_start = path.index(neighbor) if neighbor in path else 0
                    cycle = path[cycle_start:] + [neighbor]
                    return cycle
            
            rec_stack.remove(node)
            return None
        
        for node in self.tasks:
            if node not in visited:
                dfs(node, [])
        
        return cycles
    
    def get_tasks_in_cycles(self) -> Set[Any]:
        """Get set of task IDs that are part of circular dependencies."""
        cycles = self.detect_circular_dependencies()
        cycle_tasks = set()
        for cycle in cycles:
            cycle_tasks.update(cycle)
        return cycle_tasks
    
    def get_dependency_depth(self, task_id: Any) -> int:
        """
        Calculate how deep in the dependency chain a task is.
        Tasks with no dependencies have depth 0.
        """
        visited = set()
        
        def get_depth(tid):
            if tid in visited:
                return 0  # Circular dependency, stop
            visited.add(tid)
            
            deps = self.graph.get(tid, [])
            if not deps:
                return 0
            return 1 + max(get_depth(d) for d in deps)
        
        return get_depth(task_id)
    
    def get_blocking_count(self, task_id: Any) -> int:
        """Count how many tasks depend on this task (directly or indirectly)."""
        visited = set()
        
        def count_dependents(tid):
            if tid in visited:
                return 0
            visited.add(tid)
            
            dependents = self.reverse_graph.get(tid, [])
            count = len(dependents)
            for dep in dependents:
                count += count_dependents(dep)
            return count
        
        return count_dependents(task_id)
    
    def get_graph_visualization_data(self) -> Dict[str, Any]:
        """
        Generate data for visualizing the dependency graph.
        Returns nodes and edges for frontend rendering.
        """
        cycles = self.detect_circular_dependencies()
        cycle_tasks = self.get_tasks_in_cycles()
        
        nodes = []
        edges = []
        
        for task_id, task in self.tasks.items():
            nodes.append({
                'id': task_id,
                'title': task.get('title', f'Task {task_id}'),
                'in_cycle': task_id in cycle_tasks,
                'depth': self.get_dependency_depth(task_id),
                'blocking_count': self.get_blocking_count(task_id)
            })
        
        for task_id, deps in self.graph.items():
            for dep_id in deps:
                is_cycle_edge = task_id in cycle_tasks and dep_id in cycle_tasks
                edges.append({
                    'from': task_id,
                    'to': dep_id,
                    'is_cycle': is_cycle_edge
                })
        
        return {
            'nodes': nodes,
            'edges': edges,
            'cycles': cycles,
            'has_cycles': len(cycles) > 0
        }


# ===========================================
# Learning System
# ===========================================

# Storage for user feedback
FEEDBACK_FILE = os.path.join(os.path.dirname(__file__), 'user_feedback.json')

# Weight adjustments based on feedback
DEFAULT_WEIGHTS = {
    'urgency': 1.0,
    'importance': 1.0,
    'effort': 1.0,
    'dependency': 1.0
}


def load_feedback() -> Dict[str, Any]:
    """Load user feedback from storage."""
    try:
        if os.path.exists(FEEDBACK_FILE):
            with open(FEEDBACK_FILE, 'r') as f:
                return json.load(f)
    except Exception:
        pass
    return {'weights': DEFAULT_WEIGHTS.copy(), 'feedback_history': []}


def save_feedback(feedback_data: Dict[str, Any]):
    """Save user feedback to storage."""
    try:
        with open(FEEDBACK_FILE, 'w') as f:
            json.dump(feedback_data, f, indent=2)
    except Exception:
        pass


def record_feedback(task_data: Dict[str, Any], was_helpful: bool, feedback_type: str = 'suggestion'):
    """
    Record user feedback about a task suggestion.
    Adjusts algorithm weights based on feedback patterns.
    """
    feedback = load_feedback()
    
    # Record the feedback
    feedback_entry = {
        'timestamp': datetime.now().isoformat(),
        'task_title': task_data.get('title', 'Unknown'),
        'was_helpful': was_helpful,
        'type': feedback_type,
        'task_characteristics': {
            'urgency_score': task_data.get('urgency_score', 0),
            'importance': task_data.get('importance', 5),
            'estimated_hours': task_data.get('estimated_hours', 2),
            'had_dependencies': bool(task_data.get('dependencies', []))
        }
    }
    feedback['feedback_history'].append(feedback_entry)
    
    # Analyze recent feedback to adjust weights
    recent_feedback = feedback['feedback_history'][-50:]  # Last 50 entries
    
    if len(recent_feedback) >= 5:
        # Calculate adjustment factors
        helpful_tasks = [f for f in recent_feedback if f['was_helpful']]
        unhelpful_tasks = [f for f in recent_feedback if not f['was_helpful']]
        
        if helpful_tasks and unhelpful_tasks:
            # Analyze what characteristics correlate with helpfulness
            helpful_avg_urgency = sum(f['task_characteristics']['urgency_score'] for f in helpful_tasks) / len(helpful_tasks)
            unhelpful_avg_urgency = sum(f['task_characteristics']['urgency_score'] for f in unhelpful_tasks) / len(unhelpful_tasks)
            
            # If high urgency tasks are more often helpful, increase urgency weight
            if helpful_avg_urgency > unhelpful_avg_urgency:
                feedback['weights']['urgency'] = min(1.5, feedback['weights']['urgency'] + 0.05)
            else:
                feedback['weights']['urgency'] = max(0.5, feedback['weights']['urgency'] - 0.05)
            
            # Similar analysis for other factors
            helpful_avg_importance = sum(f['task_characteristics']['importance'] for f in helpful_tasks) / len(helpful_tasks)
            unhelpful_avg_importance = sum(f['task_characteristics']['importance'] for f in unhelpful_tasks) / len(unhelpful_tasks)
            
            if helpful_avg_importance > unhelpful_avg_importance:
                feedback['weights']['importance'] = min(1.5, feedback['weights']['importance'] + 0.05)
            else:
                feedback['weights']['importance'] = max(0.5, feedback['weights']['importance'] - 0.05)
    
    save_feedback(feedback)
    return feedback['weights']


def get_current_weights() -> Dict[str, float]:
    """Get current algorithm weights (adjusted by learning system)."""
    feedback = load_feedback()
    return feedback.get('weights', DEFAULT_WEIGHTS.copy())


def reset_learning():
    """Reset the learning system to default weights."""
    save_feedback({'weights': DEFAULT_WEIGHTS.copy(), 'feedback_history': []})
    return DEFAULT_WEIGHTS.copy()


# ===========================================
# Eisenhower Matrix Classification
# ===========================================

def classify_eisenhower(urgency_score: int, importance: int) -> Dict[str, Any]:
    """
    Classify a task into the Eisenhower Matrix quadrant.
    
    Quadrants:
    - Q1: Urgent & Important (DO FIRST)
    - Q2: Not Urgent & Important (SCHEDULE)
    - Q3: Urgent & Not Important (DELEGATE)
    - Q4: Not Urgent & Not Important (ELIMINATE)
    """
    # Normalize scores to 0-100 scale
    urgency_normalized = min(100, urgency_score)
    importance_normalized = importance * 10  # Scale 1-10 to 0-100
    
    # Thresholds for classification
    URGENCY_THRESHOLD = 40
    IMPORTANCE_THRESHOLD = 60
    
    is_urgent = urgency_normalized >= URGENCY_THRESHOLD
    is_important = importance_normalized >= IMPORTANCE_THRESHOLD
    
    if is_urgent and is_important:
        quadrant = 'Q1'
        label = 'DO FIRST'
        action = 'Handle immediately - critical tasks'
        color = '#ef4444'  # Red
    elif not is_urgent and is_important:
        quadrant = 'Q2'
        label = 'SCHEDULE'
        action = 'Plan time for these - important for long-term goals'
        color = '#3b82f6'  # Blue
    elif is_urgent and not is_important:
        quadrant = 'Q3'
        label = 'DELEGATE'
        action = 'Can someone else do this? Or batch with similar tasks'
        color = '#f59e0b'  # Amber
    else:
        quadrant = 'Q4'
        label = 'ELIMINATE'
        action = 'Consider removing - low value activities'
        color = '#6b7280'  # Gray
    
    return {
        'quadrant': quadrant,
        'label': label,
        'action': action,
        'color': color,
        'is_urgent': is_urgent,
        'is_important': is_important,
        'urgency_normalized': urgency_normalized,
        'importance_normalized': importance_normalized,
        'x': importance_normalized,  # X-axis: Importance
        'y': urgency_normalized      # Y-axis: Urgency
    }


# ===========================================
# Core Scoring Functions
# ===========================================

def parse_date(date_input: Any) -> Optional[date]:
    """
    Safely parse various date formats into a date object.
    """
    if date_input is None:
        return None
    
    if isinstance(date_input, date) and not isinstance(date_input, datetime):
        return date_input
    
    if isinstance(date_input, datetime):
        return date_input.date()
    
    if isinstance(date_input, str):
        formats = [
            '%Y-%m-%d', '%Y/%m/%d', '%d-%m-%Y', '%d/%m/%Y', '%m-%d-%Y', '%m/%d/%Y',
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_input.strip(), fmt).date()
            except ValueError:
                continue
        return None
    
    return None


def calculate_importance_score(importance: int) -> int:
    """Calculate importance score from user-defined priority."""
    importance = max(1, min(10, importance))
    return importance * 5


def calculate_effort_score(estimated_hours: int) -> int:
    """Calculate effort score - rewards quick wins."""
    if estimated_hours < 0:
        estimated_hours = 1
    
    if estimated_hours < 2:
        return 15
    elif estimated_hours < 4:
        return 5
    else:
        return 0


def calculate_dependency_score(task_data: Dict, dep_graph: Optional[DependencyGraph] = None) -> Tuple[int, Dict]:
    """
    Calculate score based on dependencies using the dependency graph.
    Also returns dependency analysis info.
    """
    score = 0
    task_id = task_data.get('id')
    dependencies = task_data.get('dependencies', [])
    
    dep_info = {
        'has_dependencies': bool(dependencies),
        'dependency_count': len(dependencies),
        'in_cycle': False,
        'blocking_count': 0,
        'depth': 0
    }
    
    # Bonus for having no dependencies
    if not dependencies:
        score += 10
    
    if dep_graph and task_id:
        # Check if in circular dependency
        cycle_tasks = dep_graph.get_tasks_in_cycles()
        if task_id in cycle_tasks:
            dep_info['in_cycle'] = True
            score -= 20  # Penalty for being in a cycle (can't be completed normally)
        
        # Bonus for blocking other tasks
        blocking_count = dep_graph.get_blocking_count(task_id)
        dep_info['blocking_count'] = blocking_count
        score += min(blocking_count * 5, 15)
        
        # Depth in dependency chain
        depth = dep_graph.get_dependency_depth(task_id)
        dep_info['depth'] = depth
    
    return score, dep_info


def calculate_task_score(task_data: Dict[str, Any], all_tasks: Optional[List[Dict]] = None, 
                         use_date_intelligence: bool = True, use_learning: bool = True) -> Dict[str, Any]:
    """
    Calculate the complete priority score for a task.
    Enhanced with date intelligence, dependency graph, and learning system.
    """
    result = dict(task_data)
    
    # Get learning weights
    weights = get_current_weights() if use_learning else DEFAULT_WEIGHTS
    
    # Handle missing values
    importance = task_data.get('importance')
    if importance is None or not isinstance(importance, (int, float)):
        importance = 5
    importance = int(importance)
    
    estimated_hours = task_data.get('estimated_hours')
    if estimated_hours is None or not isinstance(estimated_hours, (int, float)):
        estimated_hours = 2
    estimated_hours = int(estimated_hours)
    
    # Parse due date
    due_date = parse_date(task_data.get('due_date'))
    
    # Calculate urgency with date intelligence
    if due_date is None:
        days_until_due = 999
        working_days_until_due = 999
        urgency_score = 0
        is_overdue = False
        date_context = "No due date"
    elif use_date_intelligence:
        urgency_score, working_days_until_due, is_overdue, date_context = calculate_urgency_with_date_intelligence(due_date)
        days_until_due = (due_date - date.today()).days
    else:
        today = date.today()
        days_until_due = (due_date - today).days
        working_days_until_due = days_until_due
        date_context = f"{days_until_due} days"
        is_overdue = days_until_due < 0
        # Simple urgency calculation
        if is_overdue:
            urgency_score = 100
        elif days_until_due == 0:
            urgency_score = 75
        elif days_until_due <= 3:
            urgency_score = 50
        elif days_until_due <= 7:
            urgency_score = 25
        else:
            urgency_score = 0
    
    # Build dependency graph if we have all tasks
    dep_graph = DependencyGraph(all_tasks) if all_tasks else None
    
    # Calculate component scores
    importance_score = calculate_importance_score(importance)
    effort_score = calculate_effort_score(estimated_hours)
    dependency_score, dep_info = calculate_dependency_score(task_data, dep_graph)
    
    # Apply learning weights
    weighted_urgency = urgency_score * weights.get('urgency', 1.0)
    weighted_importance = importance_score * weights.get('importance', 1.0)
    weighted_effort = effort_score * weights.get('effort', 1.0)
    weighted_dependency = dependency_score * weights.get('dependency', 1.0)
    
    # Total score
    total_score = int(weighted_urgency + weighted_importance + weighted_effort + weighted_dependency)
    
    # Determine status label
    if total_score >= 150:
        status_label = "CRITICAL"
    elif total_score >= 100:
        status_label = "HIGH"
    elif total_score >= 60:
        status_label = "MEDIUM"
    else:
        status_label = "LOW"
    
    # Eisenhower Matrix classification
    eisenhower = classify_eisenhower(urgency_score, importance)
    
    # Add scoring details to result
    result.update({
        'score': total_score,
        'urgency_score': urgency_score,
        'importance_score': importance_score,
        'effort_score': effort_score,
        'dependency_score': dependency_score,
        'days_until_due': days_until_due if days_until_due != 999 else None,
        'working_days_until_due': working_days_until_due if working_days_until_due != 999 else None,
        'is_overdue': is_overdue,
        'status_label': status_label,
        'date_context': date_context,
        'dependency_info': dep_info,
        'eisenhower': eisenhower,
        'weights_applied': weights
    })
    
    # Convert date back to string for JSON serialization
    if due_date:
        result['due_date'] = due_date.isoformat()
    
    return result


def analyze_tasks(tasks: List[Dict[str, Any]], strategy: str = 'smart', 
                  use_date_intelligence: bool = True, use_learning: bool = True) -> List[Dict[str, Any]]:
    """
    Analyze and sort a list of tasks by priority.
    """
    if not tasks:
        return []
    
    # Calculate scores for all tasks
    scored_tasks = []
    for task in tasks:
        scored_task = calculate_task_score(task, tasks, use_date_intelligence, use_learning)
        scored_tasks.append(scored_task)
    
    # Sort based on strategy
    if strategy == 'deadline':
        scored_tasks.sort(
            key=lambda t: (t['days_until_due'] is None, t['days_until_due'] or 999)
        )
    elif strategy == 'importance':
        scored_tasks.sort(key=lambda t: -t.get('importance', 5))
    elif strategy == 'quick_wins':
        scored_tasks.sort(key=lambda t: t.get('estimated_hours', 999))
    elif strategy == 'eisenhower':
        # Sort by Eisenhower quadrant (Q1 first, then Q2, Q3, Q4)
        quadrant_order = {'Q1': 0, 'Q2': 1, 'Q3': 2, 'Q4': 3}
        scored_tasks.sort(key=lambda t: (
            quadrant_order.get(t.get('eisenhower', {}).get('quadrant', 'Q4'), 4),
            -t['score']
        ))
    else:
        # Default 'smart' strategy
        scored_tasks.sort(key=lambda t: -t['score'])
    
    return scored_tasks


def get_dependency_graph(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Get the dependency graph visualization data for tasks."""
    if not tasks:
        return {'nodes': [], 'edges': [], 'cycles': [], 'has_cycles': False}
    
    graph = DependencyGraph(tasks)
    return graph.get_graph_visualization_data()


def get_eisenhower_matrix(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Organize tasks into Eisenhower Matrix quadrants.
    """
    scored_tasks = analyze_tasks(tasks, 'smart')
    
    matrix = {
        'Q1': {'label': 'DO FIRST', 'description': 'Urgent & Important', 'color': '#ef4444', 'tasks': []},
        'Q2': {'label': 'SCHEDULE', 'description': 'Not Urgent & Important', 'color': '#3b82f6', 'tasks': []},
        'Q3': {'label': 'DELEGATE', 'description': 'Urgent & Not Important', 'color': '#f59e0b', 'tasks': []},
        'Q4': {'label': 'ELIMINATE', 'description': 'Not Urgent & Not Important', 'color': '#6b7280', 'tasks': []}
    }
    
    for task in scored_tasks:
        quadrant = task.get('eisenhower', {}).get('quadrant', 'Q4')
        matrix[quadrant]['tasks'].append(task)
    
    # Add counts
    for q in matrix:
        matrix[q]['count'] = len(matrix[q]['tasks'])
    
    return matrix


def get_top_suggestions(tasks: List[Dict[str, Any]], count: int = 3) -> Dict[str, Any]:
    """Get top task suggestions with explanations."""
    if not tasks:
        return {
            'suggestions': [],
            'summary': "No tasks provided. Add some tasks to get started!"
        }
    
    scored_tasks = analyze_tasks(tasks, 'smart')
    
    # Filter out tasks in circular dependencies for suggestions
    valid_tasks = [t for t in scored_tasks if not t.get('dependency_info', {}).get('in_cycle', False)]
    
    top_tasks = valid_tasks[:count]
    
    suggestions = []
    for i, task in enumerate(top_tasks, 1):
        explanation = generate_explanation(task, i)
        suggestions.append({
            'rank': i,
            'task': task,
            'explanation': explanation
        })
    
    # Generate summary
    overdue_count = sum(1 for t in scored_tasks if t.get('is_overdue'))
    critical_count = sum(1 for t in scored_tasks if t.get('status_label') == 'CRITICAL')
    cycle_count = sum(1 for t in scored_tasks if t.get('dependency_info', {}).get('in_cycle', False))
    
    if cycle_count > 0:
        summary = f"⚠️ {cycle_count} task(s) have circular dependencies! Resolve these first."
    elif overdue_count > 0:
        summary = f"⚠️ You have {overdue_count} overdue task(s)! Focus on clearing these first."
    elif critical_count > 0:
        summary = f"🔥 {critical_count} critical task(s) need attention. Stay focused!"
    else:
        summary = f"📋 You have {len(scored_tasks)} task(s). Here's your optimized priority list."
    
    return {
        'suggestions': suggestions,
        'summary': summary,
        'total_tasks': len(scored_tasks),
        'overdue_count': overdue_count,
        'critical_count': critical_count,
        'cycle_count': cycle_count,
        'learning_weights': get_current_weights()
    }


def generate_explanation(task: Dict, rank: int) -> str:
    """Generate a human-readable explanation for why a task is prioritized."""
    reasons = []
    
    # Check for circular dependency
    if task.get('dependency_info', {}).get('in_cycle'):
        reasons.append("🔄 Part of circular dependency - needs resolution")
    
    # Check for overdue
    if task.get('is_overdue'):
        days_overdue = abs(task.get('days_until_due', 0))
        reasons.append(f"⚠️ OVERDUE by {days_overdue} day(s)")
    elif task.get('days_until_due') is not None:
        days = task['days_until_due']
        working_days = task.get('working_days_until_due', days)
        if days == 0:
            reasons.append("📅 Due TODAY")
        elif working_days <= 3:
            reasons.append(f"📅 {task.get('date_context', f'{days} days')}")
    
    # Check importance
    importance = task.get('importance', 5)
    if importance >= 8:
        reasons.append(f"🔴 High importance ({importance}/10)")
    elif importance >= 5:
        reasons.append(f"🟡 Medium importance ({importance}/10)")
    
    # Check effort
    hours = task.get('estimated_hours', 0)
    if hours < 2:
        reasons.append(f"⚡ Quick task (~{hours}h)")
    
    # Eisenhower quadrant
    eisenhower = task.get('eisenhower', {})
    if eisenhower.get('quadrant') == 'Q1':
        reasons.append("🎯 Do First (Urgent & Important)")
    
    # Blocking tasks
    blocking = task.get('dependency_info', {}).get('blocking_count', 0)
    if blocking > 0:
        reasons.append(f"🔗 Blocks {blocking} other task(s)")
    
    if reasons:
        return " • ".join(reasons)
    else:
        return "Balanced priority based on all factors."
