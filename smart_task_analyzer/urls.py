"""
URL configuration for smart_task_analyzer project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from tasks.views import (
    FrontendAppView,
    PersistentTaskViewSet,
    TaskAnalysisView,
    TaskFeedbackView,
    TaskSuggestionView,
)

router = DefaultRouter()
router.register("api/persisted-tasks", PersistentTaskViewSet, basename="persisted-task")

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/tasks/analyze/', TaskAnalysisView.as_view(), name='task-analyze'),
    path('api/tasks/suggest/', TaskSuggestionView.as_view(), name='task-suggest'),
    path('api/tasks/feedback/', TaskFeedbackView.as_view(), name='task-feedback'),
    path('', FrontendAppView.as_view(), name='home'),
    path('', include(router.urls)),
]
