"""
Job Tracking Service.
Assigns a UUID to every request for traceability.
"""
import uuid
import logging

logger = logging.getLogger(__name__)

class JobTracker:
    @staticmethod
    def generate_job_id() -> str:
        return str(uuid.uuid4())

    @staticmethod
    def log_request(job_id: str, endpoint: str, client_ip: str) -> None:
        logger.info(f"Job {job_id} | Endpoint: {endpoint} | IP: {client_ip}")