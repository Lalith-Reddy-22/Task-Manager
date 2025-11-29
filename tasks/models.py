from django.db import models


class Task(models.Model):
    """
    Represents a task with priority-related attributes.
    
    Fields:
        title: The name/description of the task
        due_date: When the task is due
        importance: Priority level from 1 (low) to 10 (critical)
        estimated_hours: How long the task is expected to take
        dependencies: JSON list of task IDs that must be completed first
        created_at: When the task was created
    """
    title = models.CharField(max_length=200)
    due_date = models.DateField()
    importance = models.IntegerField(default=5)  # Scale 1-10
    estimated_hours = models.IntegerField(default=1)
    dependencies = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-importance', 'due_date']

    def __str__(self):
        return self.title

    def to_dict(self):
        """Convert model instance to dictionary for scoring."""
        return {
            'id': self.id,
            'title': self.title,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'importance': self.importance,
            'estimated_hours': self.estimated_hours,
            'dependencies': self.dependencies,
        }
