"""
E-S Framework: Database Layer

SQLite-based storage for audit histories, laws, and interference catalogs.

Based on the E-S framework by Albaraa Mesawi.
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import json
import sqlite3
from contextlib import contextmanager

from ..core.models import AuditResult, Law, Interference
from ..config import get_settings

logger = logging.getLogger(__name__)


class Database:
    """
    SQLite database for the E-S framework.
    
    Stores:
    - Audit histories (for learning and debugging)
    - Extracted laws (reusable knowledge)
    - Interference catalogs (domain-specific)
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize the database.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.settings = get_settings()
        
        if db_path:
            self.db_path = Path(db_path)
        else:
            # Extract path from database URL
            db_url = self.settings.database_url
            if db_url.startswith("sqlite:///"):
                self.db_path = Path(db_url.replace("sqlite:///", ""))
            else:
                self.db_path = Path("./data/es_framework.db")
        
        # Ensure directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize schema
        self._initialize_schema()
    
    @contextmanager
    def _get_connection(self):
        """Get a database connection with automatic cleanup."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def _initialize_schema(self):
        """Create database tables if they don't exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Audit histories table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_histories (
                    id TEXT PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    query TEXT NOT NULL,
                    entity_description TEXT,
                    projection_description TEXT,
                    success INTEGER NOT NULL,
                    failure_code TEXT,
                    conclusion TEXT,
                    reasoning_summary TEXT,
                    overall_confidence REAL,
                    needs_human_review INTEGER,
                    full_result JSON
                )
            """)
            
            # Laws table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS laws (
                    id TEXT PRIMARY KEY,
                    statement TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    confidence REAL,
                    meta_stable INTEGER DEFAULT 1,
                    sources JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_used TIMESTAMP
                )
            """)
            
            # Interference catalog table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS interferences (
                    id TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    magnitude_estimate REAL,
                    probability REAL,
                    sources JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indices
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_audits_created "
                "ON audit_histories(created_at)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_laws_domain "
                "ON laws(domain)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_interferences_domain "
                "ON interferences(domain)"
            )
            
            logger.info("Database schema initialized")
    
    # ========================================
    # Audit History Operations
    # ========================================
    
    def save_audit(self, audit: AuditResult) -> str:
        """
        Save an audit result to the database.
        
        Args:
            audit: The AuditResult to save
        
        Returns:
            The audit ID
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO audit_histories (
                    id, created_at, query, entity_description,
                    projection_description, success, failure_code,
                    conclusion, reasoning_summary, overall_confidence,
                    needs_human_review, full_result
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                audit.id,
                audit.created_at.isoformat(),
                audit.projection.behavior_description,
                audit.entity.description,
                audit.projection.behavior_description,
                1 if audit.success else 0,
                audit.failure_code.value if audit.failure_code else None,
                audit.conclusion,
                audit.reasoning_summary,
                audit.overall_confidence,
                1 if audit.needs_human_review else 0,
                audit.model_dump_json()
            ))
            
            logger.info(f"Saved audit {audit.id}")
            return audit.id
    
    def save_chat_result(self, query: str, result: Dict[str, Any]) -> str:
        """
        Save a chat verification result to history.
        
        Args:
            query: The user's original query
            result: The response dict from handle_direct_verification
        
        Returns:
            The generated audit ID
        """
        import uuid
        audit_id = str(uuid.uuid4())
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO audit_histories (
                    id, created_at, query, entity_description,
                    projection_description, success, failure_code,
                    conclusion, reasoning_summary, overall_confidence,
                    needs_human_review, full_result
                ) VALUES (?, datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                audit_id,
                query,
                query,  # entity_description = query
                query,  # projection_description = query
                1 if result.get("success", False) else 0,
                None,  # failure_code
                result.get("content", ""),
                result.get("thinking_process", ""),
                (result.get("confidence", 0) / 100.0),  # Convert percentage to decimal
                0,  # needs_human_review
                json.dumps(result)
            ))
            
            logger.info(f"Saved chat result {audit_id}")
            return audit_id
    
    def get_audit(self, audit_id: str) -> Optional[AuditResult]:
        """Retrieve an audit by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT full_result FROM audit_histories WHERE id = ?",
                (audit_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return AuditResult.model_validate_json(row["full_result"])
            return None
    
    def get_recent_audits(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent audits (summary only)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, created_at, query, success, failure_code,
                       conclusion, overall_confidence
                FROM audit_histories
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def search_audits(
        self,
        query: Optional[str] = None,
        success_only: bool = False,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Search audit histories."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            sql = "SELECT * FROM audit_histories WHERE 1=1"
            params = []
            
            if query:
                sql += " AND query LIKE ?"
                params.append(f"%{query}%")
            
            if success_only:
                sql += " AND success = 1"
            
            sql += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]
    
    def delete_audit(self, audit_id: str) -> bool:
        """Delete an audit from the database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM audit_histories WHERE id = ?",
                (audit_id,)
            )
            conn.commit()
            return cursor.rowcount > 0
    
    # ========================================
    # Laws Operations
    # ========================================
    
    def save_law(self, law: Law) -> str:
        """Save a law to the database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            sources_json = json.dumps([s.model_dump() for s in law.sources])
            
            cursor.execute("""
                INSERT OR REPLACE INTO laws (
                    id, statement, domain, confidence, meta_stable,
                    sources, last_used
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                law.id,
                law.statement,
                law.domain,
                law.confidence,
                1 if law.meta_stable else 0,
                sources_json,
                datetime.now(timezone.utc).isoformat()
            ))
            
            return law.id
    
    def get_laws_by_domain(self, domain: str) -> List[Law]:
        """Get all laws for a domain."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM laws WHERE domain = ?",
                (domain,)
            )
            
            laws = []
            for row in cursor.fetchall():
                law = Law(
                    id=row["id"],
                    statement=row["statement"],
                    domain=row["domain"],
                    confidence=row["confidence"],
                    meta_stable=bool(row["meta_stable"])
                )
                laws.append(law)
            
            return laws
    
    # ========================================
    # Interference Catalog Operations
    # ========================================
    
    def save_interference(self, interference: Interference) -> str:
        """Save an interference to the catalog."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            sources_json = json.dumps([s.model_dump() for s in interference.sources])
            
            cursor.execute("""
                INSERT OR REPLACE INTO interferences (
                    id, description, domain, magnitude_estimate,
                    probability, sources
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                interference.id,
                interference.description,
                interference.domain,
                interference.magnitude_estimate,
                interference.probability,
                sources_json
            ))
            
            return interference.id
    
    def get_interferences_by_domain(self, domain: str) -> List[Interference]:
        """Get all interferences for a domain."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM interferences WHERE domain = ?",
                (domain,)
            )
            
            interferences = []
            for row in cursor.fetchall():
                interference = Interference(
                    id=row["id"],
                    description=row["description"],
                    domain=row["domain"],
                    magnitude_estimate=row["magnitude_estimate"],
                    probability=row["probability"]
                )
                interferences.append(interference)
            
            return interferences
    
    # ========================================
    # Statistics
    # ========================================
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            stats = {}
            
            cursor.execute("SELECT COUNT(*) as count FROM audit_histories")
            stats["total_audits"] = cursor.fetchone()["count"]
            
            cursor.execute(
                "SELECT COUNT(*) as count FROM audit_histories WHERE success = 1"
            )
            stats["successful_audits"] = cursor.fetchone()["count"]
            
            cursor.execute("SELECT COUNT(*) as count FROM laws")
            stats["total_laws"] = cursor.fetchone()["count"]
            
            cursor.execute("SELECT COUNT(*) as count FROM interferences")
            stats["total_interferences"] = cursor.fetchone()["count"]
            
            return stats
