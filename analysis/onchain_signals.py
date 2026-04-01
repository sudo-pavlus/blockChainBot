"""
On-chain signal processing module for the crypto trading bot.

Analyzes raw on-chain data from blockchain networks and transforms it into
actionable trading signals. Provides comprehensive assessment of:
- Bitcoin network health (mempool, hash rate, difficulty)
- Whale activity and large fund movements
- Exchange flow indicators (accumulation vs. selling pressure)
- Composite on-chain scoring system
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

from data.onchain_data import OnChainDataManager
from config import OnChainConfig

logger = logging.getLogger(__name__)


class OnChainSignalProcessor:
    """
    Processes on-chain blockchain data into actionable trading signals.
    
    Analyzes Bitcoin network health, whale activity, exchange flows, and
    generates composite scores for market sentiment analysis.
    """
    
    def __init__(self, config: Optional[OnChainConfig] = None):
        """
        Initialize the OnChainSignalProcessor.
        
        Args:
            config: OnChainConfig instance for thresholds and settings
        """
        self.config = config or OnChainConfig()
        self.data_manager = OnChainDataManager(config)
        self.logger = logger
        
        # Define thresholds for signal generation
        self.mempool_bearish_threshold = 100 * 1024 * 1024  # 100MB in bytes
        self.whale_exchange_threshold = 100_000_000  # $100M USD
    
    def analyze_btc_network(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze Bitcoin network statistics and generate signals.
        
        Evaluates:
        - Mempool size (high = congestion)
        - Hash rate trends (increasing = bullish)
        - Difficulty changes
        
        Args:
            stats: Dictionary containing Bitcoin network statistics
                  Expected keys: 'mempool_size', 'hash_rate', 'difficulty', etc.
        
        Returns:
            Dictionary with format:
            {
                'signal': str,              # 'bullish', 'bearish', or 'neutral'
                'strength': int,            # -5 to +5 (negative=bearish, positive=bullish)
                'reasons': list,            # List of analysis reasons
                'indicators': dict          # Raw indicator values
            }
        """
        signal_strength = 0
        reasons = []
        indicators = {}
        
        # Check mempool size
        mempool_size = stats.get('mempool_size', 0)
        if mempool_size:
            indicators['mempool_size_mb'] = round(mempool_size / (1024 * 1024), 2)
            if mempool_size > self.mempool_bearish_threshold:
                signal_strength -= 1
                reasons.append(
                    f"High mempool congestion: {indicators['mempool_size_mb']}MB "
                    f"(threshold: {self.mempool_bearish_threshold / (1024*1024):.0f}MB) - bearish"
                )
            else:
                reasons.append(
                    f"Mempool size healthy: {indicators['mempool_size_mb']}MB"
                )
        
        # Check hash rate trend
        hash_rate = stats.get('hash_rate', 0)
        hash_rate_trend = stats.get('hash_rate_trend', 0)
        
        if hash_rate:
            indicators['hash_rate_eh_s'] = round(hash_rate / 1e18, 2)
            
            if hash_rate_trend > 0:
                signal_strength += 1
                reasons.append(
                    f"Hash rate increasing ({hash_rate_trend:+.1%}) - "
                    f"network strength building - bullish"
                )
            elif hash_rate_trend < -0.05:
                signal_strength -= 1
                reasons.append(
                    f"Hash rate declining ({hash_rate_trend:+.1%}) - "
                    f"network weakness - bearish"
                )
            else:
                reasons.append(f"Hash rate stable ({hash_rate_trend:+.1%})")
        
        # Check difficulty
        difficulty = stats.get('difficulty', 0)
        difficulty_trend = stats.get('difficulty_trend', 0)
        
        if difficulty:
            indicators['difficulty_trillion'] = round(difficulty / 1e12, 2)
            
            if difficulty_trend > 0:
                signal_strength += 1
                reasons.append(
                    f"Difficulty increasing ({difficulty_trend:+.1%}) - "
                    f"miners confidence high - bullish"
                )
            elif difficulty_trend < -0.05:
                signal_strength -= 1
                reasons.append(
                    f"Difficulty declining ({difficulty_trend:+.1%}) - "
                    f"miner capitulation signal - bearish"
                )
        
        # Determine overall signal
        if signal_strength > 1:
            signal = 'bullish'
        elif signal_strength < -1:
            signal = 'bearish'
        else:
            signal = 'neutral'
        
        return {
            'signal': signal,
            'strength': max(-5, min(5, signal_strength)),  # Clamp to -5 to +5
            'reasons': reasons if reasons else ['Insufficient network data'],
            'indicators': indicators
        }
    
    def analyze_whale_activity(self, transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze large whale transactions on the blockchain.
        
        Identifies significant fund movements by major holders and exchanges.
        
        Args:
            transactions: List of transaction dictionaries with keys:
                         'value_usd', 'from_type', 'to_type', 'type', etc.
        
        Returns:
            Dictionary with format:
            {
                'alert_level': str,              # 'high', 'medium', 'low', 'none'
                'notable_transactions': list,    # List of notable transaction dicts
                'total_volume_usd': float,       # Total volume in analyzed transactions
                'inflow_count': int,             # Number of inflows to exchanges
                'outflow_count': int,            # Number of outflows from exchanges
                'net_signal': str                # 'accumulation', 'distribution', 'neutral'
            }
        """
        if not transactions:
            return {
                'alert_level': 'none',
                'notable_transactions': [],
                'total_volume_usd': 0,
                'inflow_count': 0,
                'outflow_count': 0,
                'net_signal': 'neutral'
            }
        
        notable_txs = []
        total_volume = 0
        inflow_count = 0
        outflow_count = 0
        
        for tx in transactions:
            value_usd = tx.get('value_usd', 0)
            from_type = tx.get('from_type', '').lower()
            to_type = tx.get('to_type', '').lower()
            tx_type = tx.get('type', '').lower()
            
            if value_usd > self.whale_exchange_threshold:
                total_volume += value_usd
                
                # Check if this is an exchange inflow or outflow
                if 'exchange' in to_type and 'exchange' not in from_type:
                    inflow_count += 1
                    direction = 'TO_EXCHANGE'
                    signal = 'distribution'
                elif 'exchange' in from_type and 'exchange' not in to_type:
                    outflow_count += 1
                    direction = 'FROM_EXCHANGE'
                    signal = 'accumulation'
                else:
                    direction = 'WALLET_TO_WALLET'
                    signal = 'transfer'
                
                notable_txs.append({
                    'value_usd': value_usd,
                    'direction': direction,
                    'from': from_type or 'unknown',
                    'to': to_type or 'unknown',
                    'type': tx_type,
                    'signal': signal
                })
        
        # Determine alert level based on volume and frequency
        alert_level = 'none'
        if total_volume > 1_000_000_000:  # > $1B
            alert_level = 'high'
        elif total_volume > 500_000_000:  # > $500M
            alert_level = 'medium'
        elif total_volume > 100_000_000:  # > $100M
            alert_level = 'low'
        
        # Determine net signal based on inflows vs outflows
        if outflow_count > inflow_count:
            net_signal = 'accumulation'
        elif inflow_count > outflow_count:
            net_signal = 'distribution'
        else:
            net_signal = 'neutral'
        
        return {
            'alert_level': alert_level,
            'notable_transactions': sorted(
                notable_txs,
                key=lambda x: x['value_usd'],
                reverse=True
            )[:10],  # Top 10 transactions
            'total_volume_usd': total_volume,
            'inflow_count': inflow_count,
            'outflow_count': outflow_count,
            'net_signal': net_signal
        }
    
    def get_exchange_flow_signal(self, chain_stats: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze exchange inflow/outflow to determine accumulation vs. selling pressure.
        
        High inflow = potential selling pressure (bearish)
        High outflow = accumulation phase (bullish)
        
        Args:
            chain_stats: Dictionary with exchange flow data
                        Expected keys: 'exchange_inflow_usd', 'exchange_outflow_usd', etc.
        
        Returns:
            Dictionary with format:
            {
                'signal': str,                      # 'bullish', 'bearish', 'neutral'
                'strength': int,                    # -5 to +5
                'inflow_usd': float,                # Total inflow amount
                'outflow_usd': float,               # Total outflow amount
                'net_flow_usd': float,              # Net (outflow - inflow)
                'flow_ratio': float,                # Outflow / Inflow ratio
                'interpretation': str               # Human-readable interpretation
            }
        """
        inflow = chain_stats.get('exchange_inflow_usd', 0)
        outflow = chain_stats.get('exchange_outflow_usd', 0)
        
        # Calculate metrics
        net_flow = outflow - inflow
        flow_ratio = outflow / inflow if inflow > 0 else 0
        
        signal_strength = 0
        interpretation = ""
        
        # Analyze inflow (bearish indicator)
        if inflow > self.whale_exchange_threshold:
            signal_strength -= 2
            interpretation = (
                f"High exchange inflow (${inflow:,.0f}) suggests "
                "selling pressure as coins enter exchanges"
            )
        elif inflow > self.whale_exchange_threshold / 2:
            signal_strength -= 1
            interpretation = (
                f"Moderate exchange inflow (${inflow:,.0f}) may indicate "
                "some selling interest"
            )
        
        # Analyze outflow (bullish indicator)
        if outflow > self.whale_exchange_threshold:
            signal_strength += 2
            interpretation = (
                f"High exchange outflow (${outflow:,.0f}) indicates "
                "accumulation - coins leaving exchanges for long-term holding"
            )
        elif outflow > self.whale_exchange_threshold / 2:
            signal_strength += 1
            interpretation = (
                f"Moderate exchange outflow (${outflow:,.0f}) suggests "
                "some accumulation activity"
            )
        
        # Override interpretation if both flows are low
        if inflow + outflow < self.whale_exchange_threshold / 2:
            interpretation = "Exchange flows are minimal - neutral market conditions"
        
        # Determine signal
        if signal_strength > 1:
            signal = 'bullish'
        elif signal_strength < -1:
            signal = 'bearish'
        else:
            signal = 'neutral'
        
        return {
            'signal': signal,
            'strength': max(-5, min(5, signal_strength)),
            'inflow_usd': inflow,
            'outflow_usd': outflow,
            'net_flow_usd': net_flow,
            'flow_ratio': flow_ratio,
            'interpretation': interpretation
        }
    
    def generate_onchain_score(self, all_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a composite on-chain score from all indicators.
        
        Combines signals from network analysis, whale activity, and exchange flows
        into a single -5 to +5 score.
        
        Args:
            all_data: Dictionary containing:
                     - 'btc_network': output from analyze_btc_network()
                     - 'whale_activity': output from analyze_whale_activity()
                     - 'exchange_flow': output from get_exchange_flow_signal()
        
        Returns:
            Dictionary with format:
            {
                'score': int,                           # -5 to +5 composite score
                'sentiment': str,                       # 'very_bullish', 'bullish', 'neutral', 'bearish', 'very_bearish'
                'component_scores': dict,               # Individual component scores
                'timestamp': str,                       # ISO 8601 timestamp
                'summary': str,                         # Human-readable summary
                'confidence': float                     # 0.0 to 1.0 confidence level
            }
        """
        component_scores = {}
        confidence_factors = []
        
        # Extract and weight component signals
        total_score = 0
        weight_sum = 0
        
        # Network analysis (40% weight)
        btc_network = all_data.get('btc_network', {})
        if btc_network:
            network_score = btc_network.get('strength', 0)
            component_scores['btc_network'] = network_score
            total_score += network_score * 0.4
            weight_sum += 0.4
            if btc_network.get('indicators'):
                confidence_factors.append(0.8)
        
        # Whale activity (35% weight)
        whale_activity = all_data.get('whale_activity', {})
        if whale_activity:
            alert_level = whale_activity.get('alert_level', 'none')
            net_signal = whale_activity.get('net_signal', 'neutral')
            
            # Convert whale signal to score
            whale_score = 0
            if net_signal == 'accumulation':
                whale_score = 2
            elif net_signal == 'distribution':
                whale_score = -2
            
            # Adjust for alert level
            if alert_level == 'high':
                whale_score = whale_score * 2
            elif alert_level == 'low':
                whale_score = whale_score * 0.5
            
            component_scores['whale_activity'] = max(-5, min(5, whale_score))
            total_score += whale_score * 0.35
            weight_sum += 0.35
            
            if whale_activity.get('notable_transactions'):
                confidence_factors.append(0.7)
        
        # Exchange flow (25% weight)
        exchange_flow = all_data.get('exchange_flow', {})
        if exchange_flow:
            flow_score = exchange_flow.get('strength', 0)
            component_scores['exchange_flow'] = flow_score
            total_score += flow_score * 0.25
            weight_sum += 0.25
            
            if exchange_flow.get('inflow_usd', 0) + exchange_flow.get('outflow_usd', 0) > 0:
                confidence_factors.append(0.8)
        
        # Calculate final score
        if weight_sum > 0:
            final_score = int(round(total_score / weight_sum))
        else:
            final_score = 0
        
        # Clamp to -5 to +5 range
        final_score = max(-5, min(5, final_score))
        
        # Determine sentiment based on score
        if final_score >= 4:
            sentiment = 'very_bullish'
        elif final_score >= 2:
            sentiment = 'bullish'
        elif final_score <= -4:
            sentiment = 'very_bearish'
        elif final_score <= -2:
            sentiment = 'bearish'
        else:
            sentiment = 'neutral'
        
        # Calculate confidence (average of all confidence factors)
        confidence = (sum(confidence_factors) / len(confidence_factors) 
                     if confidence_factors else 0.5)
        
        # Generate summary
        summary = self._generate_score_summary(
            final_score,
            sentiment,
            component_scores,
            whale_activity.get('net_signal'),
            exchange_flow.get('signal')
        )
        
        return {
            'score': final_score,
            'sentiment': sentiment,
            'component_scores': component_scores,
            'timestamp': datetime.utcnow().isoformat(),
            'summary': summary,
            'confidence': round(confidence, 2)
        }
    
    def _generate_score_summary(
        self,
        score: int,
        sentiment: str,
        components: Dict[str, int],
        whale_signal: Optional[str] = None,
        exchange_signal: Optional[str] = None
    ) -> str:
        """
        Generate a human-readable summary of the on-chain score.
        
        Args:
            score: Final composite score
            sentiment: Sentiment classification
            components: Dictionary of component scores
            whale_signal: Whale activity signal
            exchange_signal: Exchange flow signal
        
        Returns:
            Human-readable summary string
        """
        parts = [f"On-chain score: {score:+d}/5 ({sentiment})"]
        
        # Add component details
        for component, value in components.items():
            parts.append(f"  - {component}: {value:+d}")
        
        # Add interpretation
        if sentiment.startswith('very_'):
            parts.append(
                f"\nMarket is showing {sentiment.replace('_', ' ')} on-chain signals. "
            )
        else:
            parts.append(f"\nMarket shows {sentiment} on-chain signals. ")
        
        # Add whale context
        if whale_signal == 'accumulation':
            parts.append("Whale activity indicates accumulation phase.")
        elif whale_signal == 'distribution':
            parts.append("Whale activity indicates distribution/selling.")
        
        # Add exchange flow context
        if exchange_signal == 'bullish':
            parts.append("Exchange flows show accumulation tendency.")
        elif exchange_signal == 'bearish':
            parts.append("Exchange flows suggest selling pressure.")
        
        return " ".join(parts)
    
    def process_full_analysis(self) -> Dict[str, Any]:
        """
        Run a complete on-chain analysis pipeline.
        
        Fetches raw on-chain data and processes it through all analysis methods.
        
        Returns:
            Dictionary containing:
            {
                'timestamp': str,
                'btc_network': dict,        # Network analysis results
                'whale_activity': dict,     # Whale activity analysis
                'exchange_flow': dict,      # Exchange flow analysis
                'composite_score': dict,    # Overall on-chain score
                'errors': list,             # Any errors encountered
                'data_freshness': str       # Description of data freshness
            }
        """
        errors = []
        results = {
            'timestamp': datetime.utcnow().isoformat(),
            'btc_network': {},
            'whale_activity': {},
            'exchange_flow': {},
            'composite_score': {},
            'errors': errors,
            'data_freshness': 'unknown'
        }
        
        try:
            # Fetch on-chain data
            self.logger.info("Fetching on-chain data...")
            btc_overview = self.data_manager.get_btc_overview()
            
            # Extract network stats
            btc_stats = btc_overview.get('btc', {})
            network_stats = btc_stats.get('stats', {})
            
            # Analyze BTC network
            if network_stats:
                self.logger.debug("Analyzing BTC network...")
                results['btc_network'] = self.analyze_btc_network(network_stats)
            else:
                errors.append("Unable to retrieve Bitcoin network statistics")
            
            # Analyze whale activity
            try:
                self.logger.debug("Analyzing whale activity...")
                whale_txs = self.data_manager.get_whale_transactions()
                results['whale_activity'] = self.analyze_whale_activity(whale_txs)
            except Exception as e:
                self.logger.warning(f"Whale activity analysis failed: {str(e)}")
                errors.append(f"Whale analysis: {str(e)}")
                results['whale_activity'] = {
                    'alert_level': 'none',
                    'notable_transactions': [],
                    'total_volume_usd': 0,
                    'inflow_count': 0,
                    'outflow_count': 0,
                    'net_signal': 'neutral'
                }
            
            # Analyze exchange flows
            chain_stats = btc_stats.get('blockchair_stats', {})
            if chain_stats:
                self.logger.debug("Analyzing exchange flows...")
                results['exchange_flow'] = self.get_exchange_flow_signal(chain_stats)
            else:
                errors.append("Unable to retrieve exchange flow data")
                results['exchange_flow'] = {
                    'signal': 'neutral',
                    'strength': 0,
                    'inflow_usd': 0,
                    'outflow_usd': 0,
                    'net_flow_usd': 0,
                    'flow_ratio': 0,
                    'interpretation': 'Insufficient data'
                }
            
            # Generate composite score
            self.logger.debug("Generating composite on-chain score...")
            results['composite_score'] = self.generate_onchain_score({
                'btc_network': results['btc_network'],
                'whale_activity': results['whale_activity'],
                'exchange_flow': results['exchange_flow']
            })
            
            # Add data freshness note
            if not errors:
                results['data_freshness'] = 'Current (5-minute cache)'
            else:
                results['data_freshness'] = f'Partial ({len(errors)} error(s))'
            
            self.logger.info(
                f"On-chain analysis complete - Score: {results['composite_score'].get('score', 'N/A')}"
            )
            
        except Exception as e:
            self.logger.error(f"Fatal error in on-chain analysis: {str(e)}")
            errors.append(f"Fatal: {str(e)}")
            results['data_freshness'] = 'Failed'
        
        return results
