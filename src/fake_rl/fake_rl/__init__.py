"""Fake RL service: scripted stand-in for the real RL landing policy.

Used by the contract tests (offline, with the kinematic mock) and by the e2e
compose runs (``test`` profile) to exercise both the nominal handshake and the
failure behaviour of the mission service. It is NOT a learning agent.
"""
