#!/usr/bin/env python3
"""
================================================================================
Quantum Chamber Protocol (QCP) — Network Simulation
================================================================================
A behavioral simulator for the QCP networking stack, replacing TCP/IP with:
  • Equidistant spherical addressing (Q-Addr)
  • Wavefront routing (broadcast shells)
  • Bounce reflection with 8π² amplitude amplification
  • π-phase encoding for sequencing
  • Quantum superposition channels

Run:  python qcp_network_simulation.py
================================================================================

Author: Gerald Enrique Nelson Mc Kenzie
Date: 2026-05-04
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import random
import hashlib
import time
from collections import defaultdict, deque

# ==============================================================================
# CONSTANTS
# ==============================================================================
PI = np.pi
AMPLIFICATION = 8 * PI**2          # ~78.9568
A0 = 1.0                           # Baseline signal amplitude
MAX_BOUNCES = 6                    # Prevent runaway amplification

# ==============================================================================
# QCP NODE
# ==============================================================================

class QCPNode:
    """A node in the QCP network. Exists on a spherical shell."""

    def __init__(self, node_id, theta, phi, is_origin=False):
        self.node_id = node_id
        self.theta = theta
        self.phi = phi
        self.is_origin = is_origin
        self.x = np.sin(theta) * np.cos(phi)
        self.y = np.sin(theta) * np.sin(phi)
        self.z = np.cos(theta)
        self.pos = np.array([self.x, self.y, self.z])

        self.packets_sent = 0
        self.packets_received = 0
        self.packets_reflected = 0
        self.phase_buffer = {}        # phase -> payload
        self.total_amp_absorbed = 0.0

    def emit(self, payload, dst_theta, dst_phi, phase):
        """Emit a packet as an expanding spherical wavefront."""
        self.packets_sent += 1
        return {
            'src': self,
            'dst': (dst_theta, dst_phi),
            'payload': payload,
            'phase': phase,
            'amplitude': A0,
            'bounces': 0,
            'history': [self.node_id]
        }

    def receive(self, packet, all_nodes):
        """
        Receive a wavefront packet.
        If this node is the destination: absorb (deliver).
        Otherwise: reflect with 8π² amplification.
        """
        # Check if on wavefront shell
        dist_to_src = np.linalg.norm(self.pos - packet['src'].pos)
        src_dist = np.linalg.norm(packet['src'].pos)

        if abs(dist_to_src - src_dist) > 0.25:
            return []  # Not on this wavefront

        # Check if destination
        if abs(self.theta - packet['dst'][0]) < 0.15 and abs(self.phi - packet['dst'][1]) < 0.15:
            self.packets_received += 1
            self.phase_buffer[packet['phase']] = packet['payload']
            self.total_amp_absorbed += packet['amplitude']
            return []

        # Reflect with amplification
        if packet['bounces'] < MAX_BOUNCES:
            new_pkt = {
                'src': self,
                'dst': packet['dst'],
                'payload': packet['payload'],
                'phase': packet['phase'],
                'amplitude': packet['amplitude'] * AMPLIFICATION,
                'bounces': packet['bounces'] + 1,
                'history': packet['history'] + [self.node_id]
            }
            self.packets_reflected += 1
            return [new_pkt]
        return []


# ==============================================================================
# QCP CHAMBER (NETWORK)
# ==============================================================================

class QCPChamber:
    """The spherical network chamber containing all QCP nodes."""

    def __init__(self, num_nodes=50):
        self.nodes = []
        self.metrics = {'emitted': 0, 'delivered': 0, 'reflected': 0, 'max_amp': 0.0}

        # Fibonacci sphere distribution
        phi_g = (1 + np.sqrt(5)) / 2
        for i in range(num_nodes):
            if i == 0:
                node = QCPNode("ORIGIN", 0.0, 0.0, True)
                self.origin = node
            else:
                theta = np.arccos(1 - 2 * (i + 0.5) / num_nodes)
                phi_a = (2 * PI * i / phi_g) % (2 * PI)
                node = QCPNode(f"NODE-{i:02d}", theta, phi_a)
            self.nodes.append(node)

    def send(self, src_id, dst_id, data):
        """Send data using wavefront routing with π-phase encoding."""
        src = next(n for n in self.nodes if n.node_id == src_id)
        dst = next(n for n in self.nodes if n.node_id == dst_id)

        # Split into chunks and phase-encode
        chunk_size = 16
        chunks = [data[i:i+chunk_size] for i in range(0, len(data), chunk_size)]
        window = max(len(chunks) * 2, 1)

        packets = []
        for idx, chunk in enumerate(chunks):
            phase = (2 * PI * idx) / window
            packets.append(src.emit(chunk, dst.theta, dst.phi, phase))
            self.metrics['emitted'] += 1

        # Propagate wavefronts with reflections
        active = deque(packets)
        iterations = 0
        while active and iterations < 300:
            iterations += 1
            pkt = active.popleft()
            for node in self.nodes:
                if node == pkt['src']:
                    continue
                for npkt in node.receive(pkt, self.nodes):
                    active.append(npkt)
                    self.metrics['reflected'] += 1
                    self.metrics['max_amp'] = max(self.metrics['max_amp'], npkt['amplitude'])

        # Count deliveries
        dst_node = next(n for n in self.nodes if n.node_id == dst_id)
        self.metrics['delivered'] = len(dst_node.phase_buffer)

        return dst_node.phase_buffer

    def reconstruct(self, node_id):
        """Reconstruct data from phase buffer at a node."""
        node = next(n for n in self.nodes if n.node_id == node_id)
        phases = sorted(node.phase_buffer.keys())
        return b"".join([node.phase_buffer[p] for p in phases])


# ==============================================================================
# VISUALIZATION
# ==============================================================================

def plot_all(chamber, save_prefix="qcp"):
    """Generate all QCP visualization plots."""

    # 1. Topology
    fig = plt.figure(figsize=(14, 6))
    ax1 = fig.add_subplot(121, projection='3d')
    pos = np.array([[n.x, n.y, n.z] for n in chamber.nodes])
    colors = ['red' if n.is_origin else ('green' if n.packets_received > 0 
              else ('orange' if n.packets_reflected > 0 else 'steelblue')) 
              for n in chamber.nodes]
    ax1.scatter(pos[:, 0], pos[:, 1], pos[:, 2], c=colors, s=80, alpha=0.8, 
               edgecolors='black', linewidth=0.5)

    u = np.linspace(0, 2*PI, 30); v = np.linspace(0, PI, 30)
    xs = np.outer(np.cos(u), np.sin(v))
    ys = np.outer(np.sin(u), np.sin(v))
    zs = np.outer(np.ones(np.size(u)), np.cos(v))
    ax1.plot_wireframe(xs, ys, zs, alpha=0.08, color='gray', rstride=6, cstride=6)

    o = chamber.origin.pos
    ax1.scatter([o[0]], [o[1]], [o[2]], c='red', s=250, marker='*', 
               edgecolors='darkred', linewidth=2, label='Origin')
    ax1.set_title('QCP Chamber Topology')
    ax1.legend()

    ax2 = fig.add_subplot(122)
    m = chamber.metrics
    labels = ['Emitted', 'Delivered', 'Reflections']
    values = [m['emitted'], m['delivered'], m['reflected']]
    bars = ax2.bar(labels, values, color=['steelblue', 'green', 'orange'], 
                   edgecolor='black', linewidth=1.2)
    ax2.set_ylabel('Count'); ax2.set_title('QCP Metrics'); ax2.set_yscale('log')
    ax2.grid(True, alpha=0.3, which='both')
    for bar, val in zip(bars, values):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height()*1.15,
                str(val), ha='center', va='bottom', fontweight='bold')
    plt.tight_layout()
    plt.savefig(f'{save_prefix}_topology.png', dpi=150, bbox_inches='tight')
    plt.close()

    # 2. Amplitude Growth
    fig, ax = plt.subplots(figsize=(10, 5))
    bounces = np.arange(MAX_BOUNCES + 1)
    amplitudes = [A0 * (AMPLIFICATION ** n) for n in bounces]
    ax.semilogy(bounces, amplitudes, 'mo-', markersize=12, linewidth=2.5, 
               markeredgecolor='black', markeredgewidth=1.5)
    ax.fill_between(bounces, amplitudes, alpha=0.15, color='magenta')
    ax.set_xlabel('Bounce Index n', fontsize=13)
    ax.set_ylabel('Signal Amplitude A_n (log scale)', fontsize=13)
    ax.set_title(f'QCP Amplification: $A_n = A_0 \cdot (8\pi^2)^n$', fontsize=13)
    ax.grid(True, alpha=0.3, which='both'); ax.set_xticks(bounces)
    for n, a in zip(bounces, amplitudes):
        ax.annotate(f'{a:.1e}', (n, a), textcoords="offset points", 
                   xytext=(0, 12), ha='center', fontsize=9, fontweight='bold')
    plt.tight_layout()
    plt.savefig(f'{save_prefix}_amplitude.png', dpi=150, bbox_inches='tight')
    plt.close()

    # 3. Phase Encoding
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))
    num_chunks = 16
    tcp_seq = np.arange(num_chunks)
    ax1.plot(tcp_seq, np.zeros_like(tcp_seq), 'bo-', markersize=10, linewidth=2)
    ax1.set_xlabel('Sequence Number', fontsize=12)
    ax1.set_title('TCP: Linear Sequence Numbers', fontsize=12)
    ax1.set_yticks([]); ax1.grid(True, alpha=0.3)
    for i, s in enumerate(tcp_seq):
        ax1.text(s, 0.06, str(s), ha='center', fontsize=10, fontweight='bold')
    ax1.set_ylim(-0.2, 0.3)

    phases = [(2 * PI * i) / num_chunks for i in range(num_chunks)]
    scatter = ax2.scatter(np.cos(phases), np.sin(phases), c=range(num_chunks), 
                         cmap='hsv', s=180, edgecolors='black', linewidth=1.5, zorder=5)
    theta_c = np.linspace(0, 2*PI, 100)
    ax2.plot(np.cos(theta_c), np.sin(theta_c), 'k--', alpha=0.3, linewidth=1)
    for i, (px, py) in enumerate(zip(np.cos(phases), np.sin(phases))):
        ax2.annotate(f'{i}', (px*1.18, py*1.18), ha='center', fontsize=10, 
                    fontweight='bold', arrowprops=dict(arrowstyle='->', color='gray', alpha=0.5, lw=0.8))
    ax2.set_xlim(-1.5, 1.5); ax2.set_ylim(-1.5, 1.5); ax2.set_aspect('equal')
    ax2.set_xlabel('cos(Φ)', fontsize=12); ax2.set_ylabel('sin(Φ)', fontsize=12)
    ax2.set_title('QCP: π-Phase Encoding', fontsize=12); ax2.grid(True, alpha=0.3)
    plt.colorbar(scatter, ax=ax2, label='Chunk Index', shrink=0.8)
    plt.tight_layout()
    plt.savefig(f'{save_prefix}_phase.png', dpi=150, bbox_inches='tight')
    plt.close()

    print(f"[✓] Plots saved: {save_prefix}_topology.png, {save_prefix}_amplitude.png, {save_prefix}_phase.png")


# ==============================================================================
# MAIN
# ==============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("QUANTUM CHAMBER PROTOCOL (QCP) SIMULATION")
    print("=" * 60)
    print(f"Amplification Factor (8π²): {AMPLIFICATION:.6f}")
    print(f"Max Bounces: {MAX_BOUNCES}")
    print("=" * 60)

    chamber = QCPChamber(num_nodes=50)
    print(f"\nChamber: {len(chamber.nodes)} nodes (1 Origin + 49 Peers)")

    # Send data
    test_data = b"Hello QCP! Equidistant spherical data transmission."
    print(f"\nSending: ORIGIN → NODE-25")
    print(f"Payload: {test_data.decode()}")

    chamber.send("ORIGIN", "NODE-25", test_data)
    recon = chamber.reconstruct("NODE-25")

    print(f"\nMetrics:")
    print(f"  Emitted: {chamber.metrics['emitted']}")
    print(f"  Delivered: {chamber.metrics['delivered']}")
    print(f"  Reflections: {chamber.metrics['reflected']}")
    print(f"  Max Amplitude: {chamber.metrics['max_amp']:.2e}")
    print(f"  Reconstructed: {recon.decode('utf-8', errors='replace')}")
    print(f"  Integrity: {'PASS ✓' if recon == test_data else 'FAIL ✗'}")

    # Generate plots
    print("\nGenerating visualizations...")
    plot_all(chamber, save_prefix="qcp")

    print("\n[✓] Simulation complete.")
