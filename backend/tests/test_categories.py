"""Категории проектов: валидация схем и подключение роутеров."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.category import CategoryCreate
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate


class TestCategoryCreate:
    def test_trims_and_collapses_spaces(self):
        assert CategoryCreate(name="  Электроника   и  связь ").name == "Электроника и связь"

    @pytest.mark.parametrize("name", ["", "   ", "x" * 101])
    def test_rejects_invalid_name(self, name):
        with pytest.raises(ValidationError):
            CategoryCreate(name=name)


class TestProjectCategoryIds:
    def test_create_defaults_to_no_categories(self):
        assert ProjectCreate(name="P").category_ids == []

    def test_create_accepts_up_to_three(self):
        assert ProjectCreate(name="P", category_ids=[1, 2, 3]).category_ids == [1, 2, 3]

    def test_create_rejects_four(self):
        with pytest.raises(ValidationError):
            ProjectCreate(name="P", category_ids=[1, 2, 3, 4])

    def test_create_rejects_duplicates(self):
        with pytest.raises(ValidationError):
            ProjectCreate(name="P", category_ids=[1, 1])

    def test_update_none_keeps_categories(self):
        assert ProjectUpdate(name="P").category_ids is None

    def test_update_empty_list_clears_categories(self):
        assert ProjectUpdate(category_ids=[]).category_ids == []

    def test_update_rejects_four(self):
        with pytest.raises(ValidationError):
            ProjectUpdate(category_ids=[1, 2, 3, 4])


class TestProjectOutCategories:
    def test_out_defaults_to_empty_categories(self):
        out = ProjectOut(
            id=1,
            project_number=1,
            name="P",
            status="active",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        assert out.categories == []

    def test_out_with_categories(self):
        out = ProjectOut(
            id=1,
            project_number=1,
            name="P",
            status="active",
            categories=[{"id": 5, "name": "Электроника"}],
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        assert out.categories[0].name == "Электроника"


class TestPermissions:
    def test_admin_and_client_can_edit_project_categories(self, admin_user, client_user):
        from app.core.permissions import can_edit_project

        assert can_edit_project(admin_user)
        assert can_edit_project(client_user)


class TestRouters:
    def test_category_and_open_payment_routes(self):
        from app.api.categories import router as categories_router
        from app.api.open_payments import router as open_payments_router

        assert {r.path for r in categories_router.routes} == {"/api/categories"}
        assert {r.path for r in open_payments_router.routes} == {"/api/open-payments"}

    def test_projects_list_accepts_category_filter(self):
        from app.api.projects import list_projects
        import inspect

        assert "category_id" in inspect.signature(list_projects).parameters


class TestModels:
    def test_mappers_configure_with_categories(self):
        from sqlalchemy.orm import configure_mappers

        import app.models  # noqa: F401
        from app.models.category import project_categories
        from app.models.project import Project

        configure_mappers()
        assert "categories" in Project.__mapper__.relationships
        assert {c.name for c in project_categories.columns} == {
            "project_id",
            "category_id",
        }
