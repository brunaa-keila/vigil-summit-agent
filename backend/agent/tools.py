"""
Tool definitions for the Vigil Agent (OpenAI/Groq tool format).
Each tool maps to a service call in the backend.
"""

AGENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_lead_info",
            "description": (
                "Retrieves complete information about a lead, including enrichment data, "
                "registration status, communications history, and current funnel stage."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    }
                },
                "required": ["lead_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_leads",
            "description": (
                "Searches for leads by name, email, company, or funnel stage. "
                "Returns a list of matching leads."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search term (name, email, or company)."
                    },
                    "funnel_stage": {
                        "type": "string",
                        "description": "Filter by funnel stage.",
                        "enum": ["captured", "enriched", "confirmed", "no_show", "attended",
                                 "follow_up", "meeting_scheduled", "converted", "disqualified"]
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default 10)."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "enrich_lead",
            "description": (
                "Triggers AI-powered enrichment for a lead. Collects public information and "
                "generates a personalization profile. Updates the lead's funnel stage to 'enriched'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead to enrich."
                    }
                },
                "required": ["lead_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_communication",
            "description": (
                "Sends a personalized communication (email or WhatsApp) to a lead. "
                "Uses AI to generate the message content based on the lead's profile and enrichment data. "
                "Logs the communication in the database."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    },
                    "channel": {
                        "type": "string",
                        "description": "Communication channel.",
                        "enum": ["email", "whatsapp"]
                    },
                    "step_name": {
                        "type": "string",
                        "description": "Identifier for this communication step (e.g., 'confirmation', 'reminder_7d', 'follow_up_day3')."
                    },
                    "phase": {
                        "type": "string",
                        "description": "Funnel phase for this communication.",
                        "enum": ["pre_event", "post_event"]
                    },
                    "custom_objective": {
                        "type": "string",
                        "description": "Optional: custom objective/context to override the default for this step."
                    }
                },
                "required": ["lead_id", "channel", "step_name", "phase"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_lead_stage",
            "description": "Updates the funnel stage of a lead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    },
                    "new_stage": {
                        "type": "string",
                        "description": "New funnel stage.",
                        "enum": ["captured", "enriched", "confirmed", "no_show", "attended",
                                 "follow_up", "meeting_scheduled", "converted", "disqualified"]
                    },
                    "reason": {
                        "type": "string",
                        "description": "Reason for the stage change."
                    }
                },
                "required": ["lead_id", "new_stage"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_meeting",
            "description": (
                "Schedules a commercial meeting (demo) for a lead. "
                "Updates the lead's funnel stage to 'meeting_scheduled'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    },
                    "scheduled_at": {
                        "type": "string",
                        "description": "ISO 8601 datetime for the meeting (e.g., '2026-06-20T14:00:00')."
                    },
                    "meeting_type": {
                        "type": "string",
                        "description": "Type of meeting.",
                        "enum": ["demo", "discovery", "proposal"]
                    },
                    "notes": {
                        "type": "string",
                        "description": "Optional notes about the meeting."
                    }
                },
                "required": ["lead_id", "scheduled_at"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_funnel_stats",
            "description": (
                "Returns overall funnel statistics: total leads per stage, "
                "communication metrics, confirmation rate, attendance rate, and meetings scheduled."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_pre_event_sequence",
            "description": (
                "Runs the complete pre-event engagement sequence for a specific lead, "
                "or for all pending leads. Sends the appropriate next scheduled communication "
                "based on the lead's current status and days until the event."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "Optional: specific lead ID. If omitted, processes all eligible leads."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_post_event_sequence",
            "description": (
                "Runs the post-event follow-up sequence for attended leads. "
                "Sends the appropriate next follow-up message based on days since the event."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "Optional: specific lead ID. If omitted, processes all attended leads."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_lead_presence",
            "description": "Marks a lead as having confirmed their presence at the event.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    }
                },
                "required": ["lead_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "mark_lead_attended",
            "description": "Marks a lead as having attended the event and optionally records session attendance.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    },
                    "session_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Optional: list of session IDs the lead attended."
                    }
                },
                "required": ["lead_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_communications_history",
            "description": "Returns the full communication history for a specific lead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "integer",
                        "description": "The unique ID of the lead."
                    }
                },
                "required": ["lead_id"]
            }
        }
    }
]
