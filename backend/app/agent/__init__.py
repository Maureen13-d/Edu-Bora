"""The learning companion: an agent that plans one teaching action per learner turn.

policy.py  deterministic rules the AI cannot override (consent, safety, allowed actions, budget)
tools.py   the only things the agent can do, each with a typed contract
orchestrator.py  observe -> interpret -> plan -> act -> evaluate -> update
"""
