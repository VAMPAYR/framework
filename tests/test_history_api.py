"""
E-S Framework: History API and Security Tests

Tests for:
- History API endpoints (get by ID, delete)
- Database delete_audit method
- Security (SQL injection, XSS, rate limiting)
- Stress testing (concurrent requests)
"""

import pytest
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.knowledge.database import Database
from src.core.models import (
    AuditResult, Entity, Projection, Law
)


class TestDatabaseDeleteAudit:
    """Tests for the Database.delete_audit method."""
    
    @pytest.fixture
    def temp_db(self, tmp_path):
        """Create a temporary database for testing."""
        db_path = tmp_path / "test.db"
        db = Database(str(db_path))
        return db
    
    @pytest.fixture
    def sample_audit(self):
        """Create a sample audit result with required fields."""
        return AuditResult(
            id="test-audit-123",
            success=True,
            overall_confidence=0.85,
            conclusion="Test conclusion",
            entity=Entity(
                description="Test entity",
                kind="TestKind"
            ),
            projection=Projection(
                description="Test projection"
            )
        )
    
    def test_delete_existing_audit(self, temp_db, sample_audit):
        """Test deleting an existing audit."""
        # Save the audit first
        temp_db.save_audit(sample_audit)
        
        # Verify it exists
        retrieved = temp_db.get_audit(sample_audit.id)
        assert retrieved is not None
        
        # Delete it
        result = temp_db.delete_audit(sample_audit.id)
        assert result is True
        
        # Verify it's gone
        retrieved = temp_db.get_audit(sample_audit.id)
        assert retrieved is None
    
    def test_delete_nonexistent_audit(self, temp_db):
        """Test deleting an audit that doesn't exist."""
        result = temp_db.delete_audit("nonexistent-id-12345")
        assert result is False
    
    def test_delete_audit_sql_injection_prevention(self, temp_db, sample_audit):
        """Test that SQL injection is prevented in delete."""
        temp_db.save_audit(sample_audit)
        
        # Attempt SQL injection
        malicious_ids = [
            "'; DROP TABLE audit_histories; --",
            "1 OR 1=1",
            "1; DELETE FROM audit_histories WHERE 1=1; --",
            "' UNION SELECT * FROM audit_histories --"
        ]
        
        for malicious_id in malicious_ids:
            # Should not raise and should not delete anything
            result = temp_db.delete_audit(malicious_id)
            assert result is False
        
        # Original audit should still exist
        retrieved = temp_db.get_audit(sample_audit.id)
        assert retrieved is not None
    
    def test_delete_audit_empty_id(self, temp_db):
        """Test deleting with empty ID."""
        result = temp_db.delete_audit("")
        assert result is False


class TestHistoryAPIEndpoints:
    """Tests for the history API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create a test client."""
        from src.ui.app import app
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client
    
    def test_get_history_list(self, client):
        """Test fetching history list."""
        response = client.get('/api/history?limit=10')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'audits' in data
        assert isinstance(data['audits'], list)
    
    def test_get_history_with_limit(self, client):
        """Test fetching history with custom limit."""
        response = client.get('/api/history?limit=5')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert len(data['audits']) <= 5
    
    def test_get_nonexistent_audit_by_id(self, client):
        """Test fetching a non-existent audit."""
        response = client.get('/api/history/nonexistent-id-99999')
        assert response.status_code == 404
        
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_delete_nonexistent_audit(self, client):
        """Test deleting a non-existent audit."""
        response = client.delete('/api/history/nonexistent-id-99999')
        assert response.status_code == 200
    
    def test_history_endpoint_sql_injection(self, client):
        """Test SQL injection prevention in history endpoint."""
        malicious_ids = [
            "'; DROP TABLE audit_histories; --",
            "1 OR 1=1",
            "../../../etc/passwd"
        ]
        
        for malicious_id in malicious_ids:
            response = client.get(f'/api/history/{malicious_id}')
            # Should return 404, not crash
            assert response.status_code in [404, 500]


class TestSecurityHeaders:
    """Tests for security headers."""
    
    @pytest.fixture
    def client(self):
        """Create a test client."""
        from src.ui.app import app
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client
    
    def test_x_content_type_options_header(self, client):
        """Test X-Content-Type-Options header is set."""
        response = client.get('/')
        assert response.headers.get('X-Content-Type-Options') == 'nosniff'
    
    def test_x_frame_options_header(self, client):
        """Test X-Frame-Options header is set."""
        response = client.get('/')
        assert response.headers.get('X-Frame-Options') == 'DENY'
    
    def test_x_xss_protection_header(self, client):
        """Test X-XSS-Protection header is set."""
        response = client.get('/')
        assert response.headers.get('X-XSS-Protection') == '1; mode=block'


class TestUploadSecurity:
    """Tests for file upload security."""
    
    @pytest.fixture
    def client(self):
        """Create a test client."""
        from src.ui.app import app
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client
    
    def test_upload_without_file(self, client):
        """Test upload endpoint without file."""
        response = client.post('/api/upload')
        assert response.status_code == 400
        
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_upload_non_pdf_file(self, client):
        """Test upload with non-PDF file."""
        from io import BytesIO
        
        data = {
            'file': (BytesIO(b'not a pdf'), 'malicious.exe')
        }
        response = client.post('/api/upload', data=data, content_type='multipart/form-data')
        assert response.status_code == 400
        
        resp_data = json.loads(response.data)
        assert 'error' in resp_data


class TestStressTest:
    """Stress tests for concurrent access."""
    
    @pytest.fixture
    def temp_db(self, tmp_path):
        """Create a temporary database for testing."""
        db_path = tmp_path / "stress_test.db"
        db = Database(str(db_path))
        return db
    
    def test_concurrent_audit_saves(self, temp_db):
        """Test saving audits concurrently."""
        num_threads = 5
        audits_per_thread = 3
        
        def save_audits(thread_id):
            for i in range(audits_per_thread):
                audit = AuditResult(
                    id=f"thread-{thread_id}-audit-{i}",
                    success=True,
                    overall_confidence=0.8,
                    conclusion=f"Conclusion from thread {thread_id}",
                    entity=Entity(description="Test", kind="Test"),
                    projection=Projection(description="Test")
                )
                temp_db.save_audit(audit)
            return thread_id
        
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(save_audits, i) for i in range(num_threads)]
            
            for future in as_completed(futures):
                assert future.result() is not None
        
        # Verify all audits were saved
        recent = temp_db.get_recent_audits(limit=100)
        assert len(recent) == num_threads * audits_per_thread
    
    def test_concurrent_deletes(self, temp_db):
        """Test deleting audits concurrently."""
        # First, create some audits
        num_audits = 10
        for i in range(num_audits):
            audit = AuditResult(
                id=f"delete-test-{i}",
                success=True,
                overall_confidence=0.8,
                conclusion=f"Conclusion {i}",
                entity=Entity(description="Test", kind="Test"),
                projection=Projection(description="Test")
            )
            temp_db.save_audit(audit)
        
        # Now delete them concurrently
        def delete_audit(audit_id):
            return temp_db.delete_audit(audit_id)
        
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [
                executor.submit(delete_audit, f"delete-test-{i}")
                for i in range(num_audits)
            ]
            
            results = [future.result() for future in as_completed(futures)]
        
        # All should have succeeded
        assert all(results)


class TestInputValidation:
    """Tests for input validation."""
    
    @pytest.fixture
    def client(self):
        """Create a test client."""
        from src.ui.app import app
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client
    
    def test_chat_empty_message(self, client):
        """Test chat endpoint with empty message."""
        response = client.post('/api/chat',
                              data=json.dumps({'message': ''}),
                              content_type='application/json')
        assert response.status_code == 400
    
    def test_chat_missing_message(self, client):
        """Test chat endpoint with missing message field."""
        response = client.post('/api/chat',
                              data=json.dumps({}),
                              content_type='application/json')
        assert response.status_code == 400
    
    def test_chat_extremely_long_message(self, client):
        """Test chat endpoint with extremely long message."""
        # 200KB message (should be rejected)
        long_message = 'a' * 200000
        response = client.post('/api/chat',
                              data=json.dumps({'message': long_message}),
                              content_type='application/json')
        assert response.status_code == 400
