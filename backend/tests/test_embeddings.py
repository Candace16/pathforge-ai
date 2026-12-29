import pytest
from unittest.mock import patch, MagicMock
from app.services.embedding_service import build_resource_embedding_text, generate_embedding
from app.config import settings
import numpy as np

class MockResource:
    def __init__(self):
        self.title = "Test Course"
        self.resource_type = "course"
        self.provider = "Test Provider"
        self.description = "A great course on ML."

def test_deterministic_embedding_text():
    resource = MockResource()
    skills = ["Python", "Machine Learning"]
    
    text = build_resource_embedding_text(resource, skills)
    
    # Must include title, type, provider, description
    assert "Title: Test Course" in text
    assert "Type: course" in text
    assert "Provider: Test Provider" in text
    assert "Description: A great course on ML." in text
    
    # Skills must be sorted deterministically
    assert "Skills: Machine Learning, Python" in text

def test_missing_data_embedding_text():
    resource = MockResource()
    resource.provider = None
    resource.description = ""
    
    text = build_resource_embedding_text(resource, [])
    
    assert "Title: Test Course" in text
    assert "Provider:" not in text
    assert "Description:" not in text
    assert "Skills:" not in text

@patch("app.services.embedding_service.get_embedding_model")
def test_dimension_validation(mock_get_model):
    # Setup mock response
    mock_model = MagicMock()
    
    # Return wrong dimension (e.g. 10) instead of 384
    # encode returns a list/array of embeddings
    mock_model.encode.return_value = np.array([[0.1] * 10])
    mock_get_model.return_value = mock_model
    
    with pytest.raises(ValueError, match="Expected embedding dimension 384, but got 10"):
        generate_embedding("Test text")

@patch("app.services.embedding_service.get_embedding_model")
def test_provider_failure_handling(mock_get_model):
    mock_model = MagicMock()
    mock_model.encode.side_effect = Exception("Model Error")
    mock_get_model.return_value = mock_model
    
    with pytest.raises(RuntimeError, match="Embedding provider failure: Model Error"):
        generate_embedding("Test text")
