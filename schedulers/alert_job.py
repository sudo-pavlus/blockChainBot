"""
Alert monitoring job wrapper for APScheduler.

Provides a simple job function that APScheduler can execute periodically
to run the alert monitoring cycle.
"""

import logging
from typing import Dict, Any

from schedulers.alert_monitor import AlertMonitor
from config import BotConfig

logger = logging.getLogger(__name__)


def run_alert_monitor_job() -> Dict[str, Any]:
    """
    Execute the alert monitoring cycle job.
    
    Creates an AlertMonitor instance, runs a complete alert cycle checking
    for price spikes, whale transactions, and volume anomalies, and logs
    the results.
    
    This function is designed to be called by APScheduler on a periodic basis.
    
    Returns:
        Dictionary with alert summary containing:
        - price_alerts: Number of price spike alerts found
        - whale_alerts: Number of whale transaction alerts found
        - volume_alerts: Number of volume anomaly alerts found
        - total_alerts: Total number of alerts triggered
        - alerts_sent: Number of alerts successfully sent
        - timestamp: When the cycle started
        - duration_seconds: How long the cycle took
        - error: Error message if cycle failed (optional)
    
    Raises:
        No exceptions are raised - all errors are logged and returned in summary
    """
    try:
        logger.info("Alert monitor job started")
        
        # Create alert monitor instance
        alert_monitor = AlertMonitor()
        
        # Run the alert checking cycle
        result = alert_monitor.run_alert_cycle()
        
        # Log the summary
        if 'error' in result:
            logger.error(
                f"Alert monitor job completed with error: {result['error']}"
            )
        else:
            logger.info(
                f"Alert monitor job completed: "
                f"{result['total_alerts']} alerts triggered, "
                f"{result['alerts_sent']} sent, "
                f"{result['duration_seconds']:.2f}s elapsed"
            )
        
        return result
    
    except Exception as e:
        logger.error(
            f"Unexpected error in alert monitor job: {e}",
            exc_info=True
        )
        return {
            'error': f"Alert monitor job failed: {str(e)}",
            'total_alerts': 0,
            'alerts_sent': 0
        }
