"""API documentation for the AI Agent WebSocket Server.

Extracted from ``websocket_server.py`` so the server module stays focused on
runtime logic. Served verbatim by the ``GET /agentAPIDoc`` endpoint.
"""

API_DOCUMENTATION = {
    "title": "AI Agent WebSocket Server API",
    "version": "1.0.0",
    "description": "RESTful API and WebSocket server for AI Agent with real-time communication capabilities",
    "base_url": "http://localhost:8000",  # Update this to match your deployment
    "authentication": {
        "description": "Most endpoints require authentication using JWT Bearer tokens",
        "flow": [
            "1. (New users) Call POST /api/auth/register with email, username and password",
            "2. Call POST /api/auth/login with username and password",
            "3. Receive access_token from login response (contains sub=username and email)",
            "4. Include 'Authorization: Bearer <token>' header in subsequent requests",
            "5. Threads and crons are scoped to the authenticated user's username"
        ],
        "header_format": {
            "name": "Authorization",
            "value": "Bearer <your-jwt-token>",
            "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
        },
        "endpoints_requiring_auth": [
            "GET /api/threads",
            "GET /api/thread/{thread_id}",
            "GET /api/thread/{thread_id}/message_count",
            "GET /api/thread/{thread_id}/interrupts",
            "POST /api/thread/{thread_id}/resume",
            "DELETE /api/thread/{thread_id}",
            "POST /api/crons",
            "GET /api/crons",
            "GET /api/crons/{cron_id}",
            "PATCH /api/crons/{cron_id}",
            "DELETE /api/crons/{cron_id}",
            "WebSocket /ws"
        ],
        "endpoints_not_requiring_auth": [
            "GET /api/health",
            "POST /api/auth/login",
            "POST /api/auth/register",
            "GET /",
            "GET /agentAPIDoc"
        ]
    },
    "endpoints": {
        "GET /": {
            "description": "Serve the main HTML page with WebSocket client interface",
            "parameters": None,
            "response": {
                "type": "HTML",
                "description": "Complete HTML page with embedded JavaScript for WebSocket client"
            },
            "example": {
                "request": "GET http://localhost:8000/",
                "response": "HTML page with WebSocket client interface"
            }
        },
        "GET /agentAPIDoc": {
            "description": "Get comprehensive API documentation",
            "parameters": None,
            "response": {
                "type": "JSON",
                "description": "Complete API documentation with examples"
            },
            "example": {
                "request": "GET http://localhost:8000/agentAPIDoc",
                "response": {
                    "title": "AI Agent WebSocket Server API",
                    "version": "1.0.0",
                    "endpoints": {
                        "GET /": "Main HTML page with WebSocket client interface",
                        "GET /agentAPIDoc": "API documentation endpoint",
                        "GET /api/health": "Health check endpoint (no auth required)",
                        "POST /api/auth/register": "Register a new user (email, username, password)",
                        "GET /api/threads": "Get thread IDs owned by the authenticated user (requires auth)",
                        "GET /api/thread/{thread_id}": "Get specific thread (owner only; 404 otherwise)",
                        "GET /api/thread/{thread_id}/message_count": "Get message count for specific thread (owner only)",
                        "GET /api/thread/{thread_id}/interrupts": "List pending interrupts for a thread (owner only)",
                        "POST /api/thread/{thread_id}/resume": "Resume an interrupted thread with a human response (owner only)",
                        "DELETE /api/thread/{thread_id}": "Delete specific thread (owner only)",
                        "POST /api/crons": "Create or update a cron job (requires auth)",
                        "GET /api/crons": "List cron jobs (requires auth)",
                        "GET /api/crons/{cron_id}": "Get one cron job (requires auth)",
                        "PATCH /api/crons/{cron_id}": "Enable/disable a cron job (requires auth)",
                        "DELETE /api/crons/{cron_id}": "Delete a cron job (requires auth)",
                        "WebSocket /ws": "WebSocket endpoint (requires auth)"
                    }
                }
            }
        },
        "GET /api/threads": {
            "description": "Get all distinct thread IDs from the database",
            "parameters": None,
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "List of all available thread IDs with metadata",
                "schema": {
                    "type": "object",
                    "properties": {
                        "threads": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "thread_id": {"type": "string"},
                                    "created_at": {"type": "string", "format": "datetime"}
                                }
                            }
                        }
                    }
                }
            },
            "example": {
                "request": {
                    "method": "GET",
                    "url": "http://localhost:8000/api/threads",
                    "headers": {
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    }
                },
                "response": {
                    "threads": [
                        {
                            "thread_id": "thread_abc123_1640995200000",
                            "created_at": "2024-01-01T00:00:00Z"
                        }
                    ]
                }
            }
        },
        "GET /api/health": {
            "description": "Simple health check endpoint",
            "parameters": None,
            "response": {
                "type": "JSON",
                "description": "Health status of the server and database connection",
                "schema": {
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "enum": ["ok", "error"]},
                        "message": {"type": "string"}
                    }
                }
            },
            "example": {
                "request": "GET http://localhost:8000/api/health",
                "response": {
                    "status": "ok",
                    "message": "Database connection successful"
                }
            }
        },
        "POST /api/auth/login": {
            "description": "Login with username and password to get JWT authentication token",
            "parameters": {
                "username": {
                    "type": "string",
                    "description": "User's username",
                    "required": True
                },
                "password": {
                    "type": "string",
                    "description": "User's password",
                    "required": True
                }
            },
            "response": {
                "type": "JSON",
                "description": "JWT access token for authenticated requests",
                "schema": {
                    "type": "object",
                    "properties": {
                        "access_token": {"type": "string"},
                        "token_type": {"type": "string", "enum": ["bearer"]}
                    }
                }
            },
            "example": {
                "request": {
                    "method": "POST",
                    "url": "http://localhost:8000/api/auth/login",
                    "headers": {"Content-Type": "application/json"},
                    "body": {
                        "username": "john_doe",
                        "password": "secure_password"
                    }
                },
                "response": {
                    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature",
                    "token_type": "bearer"
                }
            }
        },
        "POST /api/auth/register": {
            "description": "Register a new user with email, username and password. "
                           "Usernames are unique case-insensitively; a taken username "
                           "returns 409 with detail 'Username is taken'.",
            "parameters": {
                "email": {
                    "type": "string",
                    "description": "User's email address (also used as the calendar ID)",
                    "required": True
                },
                "username": {
                    "type": "string",
                    "description": "Unique login name (used for thread ownership)",
                    "required": True
                },
                "password": {
                    "type": "string",
                    "description": "User's password (minimum 8 characters)",
                    "required": True
                }
            },
            "response": {
                "type": "JSON",
                "description": "Registration confirmation (201 Created)",
                "schema": {
                    "type": "object",
                    "properties": {
                        "success": {"type": "boolean"},
                        "username": {"type": "string"},
                        "email": {"type": "string"}
                    }
                }
            },
            "example": {
                "request": {
                    "method": "POST",
                    "url": "http://localhost:8000/api/auth/register",
                    "headers": {"Content-Type": "application/json"},
                    "body": {
                        "email": "john@example.com",
                        "username": "john_doe",
                        "password": "secure_password"
                    }
                },
                "response": {
                    "success": True,
                    "username": "john_doe",
                    "email": "john@example.com"
                }
            }
        },
        "GET /api/thread/{thread_id}": {
            "description": "Get a specific thread by thread_id, returns current state of the chat",
            "parameters": {
                "thread_id": {
                    "type": "string",
                    "description": "Unique identifier for the thread",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "List of messages in the thread. Only human, AI, and UI-visible tool "
                               "messages (write_todos, screenshot) are returned; other tool traffic "
                               "stays internal to the agent loop.",
                "schema": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "content": {
                                "oneOf": [
                                    {"type": "string"},
                                    {
                                        "type": "array",
                                        "description": "Multimodal content blocks. `screenshot` tool "
                                                       "messages use this shape: a text block holding "
                                                       "the tool's JSON payload, plus an image_url block "
                                                       "carrying the base64 PNG/JPEG data URL.",
                                        "items": {
                                            "oneOf": [
                                                {
                                                    "type": "object",
                                                    "properties": {
                                                        "type": {"type": "string", "enum": ["text"]},
                                                        "text": {"type": "string"}
                                                    }
                                                },
                                                {
                                                    "type": "object",
                                                    "properties": {
                                                        "type": {"type": "string", "enum": ["image_url"]},
                                                        "image_url": {
                                                            "type": "string",
                                                            "description": "Data URL, e.g. data:image/png;base64,<data>"
                                                        }
                                                    }
                                                }
                                            ]
                                        }
                                    }
                                ]
                            },
                            "type": {"type": "string", "enum": ["human", "ai", "tool"]},
                            "id": {"type": "string"},
                            "usage_metadata": {
                                "type": "object",
                                "properties": {
                                    "total_tokens": {"type": "number"},
                                    "input_tokens": {"type": "number"},
                                    "output_tokens": {"type": "number"}
                                }
                            }
                        }
                    }
                }
            },
            "example": {
                "request": {
                    "method": "GET",
                    "url": "http://localhost:8000/api/thread/thread_abc123_1640995200000",
                    "headers": {
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    }
                },
                "response": [
                    {
                        "content": "Hello, how can you help me?",
                        "type": "human",
                        "id": "msg1"
                    },
                    {
                        "content": "Hello! I'm here to help you with research, analysis, and various tasks. What would you like to work on?",
                        "type": "ai",
                        "id": "msg2",
                        "usage_metadata": {
                            "total_tokens": 25,
                            "input_tokens": 10,
                            "output_tokens": 15
                        }
                    },
                    {
                        "content": "Updated todo list to [{'content': 'Create a detailed list of pending tasks', 'status': 'in_progress'}, {'content': 'Recheck that the answer reached the user', 'status': 'pending'}]",
                        "type": "tool",
                        "id": "msg3"
                    },
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": "{\"success\": true, \"screenshot\": \"<image data omitted; attached as an image block>\", \"artifact_id\": \"2c0a71edf1c04d3e8ea5552dff7ed2b0\", \"url\": \"/artifacts/2c0a71edf1c04d3e8ea5552dff7ed2b0\", \"mime\": \"image/png\", \"size\": 60724}"
                            },
                            {
                                "type": "image_url",
                                "image_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...<truncated>"
                            }
                        ],
                        "type": "tool",
                        "id": "msg4"
                    }
                ]
            }
        },
        "DELETE /api/thread/{thread_id}": {
            "description": "Delete a specific thread by thread_id",
            "parameters": {
                "thread_id": {
                    "type": "string",
                    "description": "Unique identifier for the thread to delete",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "Success confirmation",
                "schema": {
                    "type": "object",
                    "properties": {
                        "success": {"type": "boolean"},
                        "message": {"type": "string"}
                    }
                }
            },
            "example": {
                "request": {
                    "method": "DELETE",
                    "url": "http://localhost:8000/api/thread/thread_abc123_1640995200000",
                    "headers": {
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    }
                },
                "response": {
                    "success": True,
                    "message": "Thread thread_abc123_1640995200000 deleted successfully"
                }
            }
        },
        "GET /api/thread/{thread_id}/message_count": {
            "description": "Get the count of messages in a specific thread by thread_id",
            "parameters": {
                "thread_id": {
                    "type": "string",
                    "description": "Unique identifier for the thread",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "Message count for the thread",
                "schema": {
                    "type": "object",
                    "properties": {
                        "thread_id": {"type": "string"},
                        "message_count": {"type": "integer"}
                    }
                }
            },
            "example": {
                "request": {
                    "method": "GET",
                    "url": "http://localhost:8000/api/thread/thread_abc123_1640995200000/message_count",
                    "headers": {
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    }
                },
                "response": {
                    "thread_id": "thread_abc123_1640995200000",
                    "message_count": 5
                }
            }
        },
        "GET /api/thread/{thread_id}/interrupts": {
            "description": "Detect pending human-in-the-loop interrupts for a thread (owner only). "
                           "Reads the thread's latest checkpoint through the shared "
                           "checkpointer-bound graph and reports any interrupts waiting for a "
                           "human response. Each `value` is a `HumanInterrupt` payload "
                           "(action_request, config, description). A thread with no pending "
                           "interrupt returns `has_pending_interrupt: false` and an empty "
                           "`interrupts` array.",
            "parameters": {
                "thread_id": {
                    "type": "string",
                    "description": "Unique identifier for the thread",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "Pending interrupts for the thread (ThreadInterruptsResponse)",
                "schema": {
                    "type": "object",
                    "required": ["thread_id", "has_pending_interrupt", "interrupts", "next"],
                    "properties": {
                        "thread_id": {
                            "type": "string",
                            "example": "thread_abc123_1640995200000"
                        },
                        "has_pending_interrupt": {
                            "type": "boolean",
                            "description": "True when at least one interrupt is waiting for a human response"
                        },
                        "interrupts": {
                            "type": "array",
                            "description": "Pending interrupts (PendingInterrupt objects)",
                            "items": {
                                "type": "object",
                                "required": ["id", "value"],
                                
                                    "id": {"type": "string"},"properties": {
                                    "value": {
                                        "type": "object",
                                        "description": "HumanInterrupt payload",
                                        "required": ["action_request", "config", "description"],
                                        "properties": {
                                            "action_request": {
                                                "type": "object",
                                                "required": ["action", "args"],
                                                "properties": {
                                                    "action": {"type": "string"},
                                                    "args": {"type": "object"}
                                                }
                                            },
                                            "config": {
                                                "type": "object",
                                                "required": [
                                                    "allow_ignore", "allow_respond",
                                                    "allow_edit", "allow_accept"
                                                ],
                                                "properties": {
                                                    "allow_ignore": {"type": "boolean"},
                                                    "allow_respond": {"type": "boolean"},
                                                    "allow_edit": {"type": "boolean"},
                                                    "allow_accept": {"type": "boolean"}
                                                }
                                            },
                                            "description": {"type": "string", "nullable": True}
                                        }
                                    },
                                    "response_schema": {
                                        "type": "object",
                                        "nullable": True,
                                        "description": "Optional JSON schema for the expected resume value"
                                    }
                                }
                            }
                        },
                        "next": {
                            "type": "array",
                            "description": "Nodes LangGraph will run when the thread resumes",
                            "items": {"type": "string"}
                        }
                    }
                }
            },
            "example": {
                "request": {
                    "method": "GET",
                    "url": "http://localhost:8000/api/thread/thread_abc123_1640995200000/interrupts",
                    "headers": {
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    }
                },
                "response_pending": {
                    "thread_id": "thread_abc123_1640995200000",
                    "has_pending_interrupt": True,
                    "interrupts": [
                        {
                            "id": "a7c3d8e1f0b24c9d",
                            "value": {
                                "action_request": {
                                    "action": "create_calendar_event",
                                    "args": {
                                        "summary": "Team sync",
                                        "start_time": "2026-12-26T10:00:00",
                                        "end_time": "2026-12-26T10:30:00"
                                    }
                                },
                                "config": {
                                    "allow_ignore": True,
                                    "allow_respond": False,
                                    "allow_edit": True,
                                    "allow_accept": True
                                },
                                "description": "Approve creating the calendar event 'Team sync' on 2026-12-26 at 10:00."
                            }
                        }
                    ],
                    "next": ["approval_node"]
                },
                "response_no_pending": {
                    "thread_id": "thread_abc123_1640995200000",
                    "has_pending_interrupt": False,
                    "interrupts": [],
                    "next": []
                }
            },
            "errors": {
                "404": "Thread not found or belongs to another user",
                "503": "Agent graph is not initialized"
            }
        },
        "POST /api/thread/{thread_id}/resume": {
            "description": "Resume a paused (interrupted) thread with a human response (owner only). "
                           "The `resume` value must match the `HumanResponse` schema and becomes "
                           "the return value of the `interrupt()` call that paused the thread. "
                           "The run continues in the background and streams its chunks to the "
                           "thread's WebSocket (same format as a normal message). Returns 409 when "
                           "the thread has no pending interrupt.",
            "parameters": {
                "thread_id": {
                    "type": "string",
                    "description": "Unique identifier for the thread",
                    "required": True
                }
            },
            "request_body": {
                "type": "object",
                "required": ["resume"],
                "properties": {
                    "resume": {
                        "type": "object",
                        "description": "HumanResponse: {type, args}. type is one of "
                                       "'accept' | 'edit' | 'response' | 'ignore'.",
                        "required": ["type", "args"],
                        "properties": {
                            "type": {
                                "type": "string",
                                "enum": ["accept", "ignore", "response", "edit"],
                                "description": "accept = approve the action as-is; edit = approve "
                                               "with modified args; response = free-text reply; "
                                               "ignore = reject/skip"
                            },
                            "args": {
                                "description": "For 'accept' and 'edit': an ActionRequest "
                                               "{action, args} (edited args for 'edit'). "
                                               "For 'response': a string. For 'ignore': null.",
                                "oneOf": [
                                    {"type": "null"},
                                    {"type": "string"},
                                    {
                                        "type": "object",
                                        "required": ["action", "args"],
                                        "properties": {
                                            "action": {"type": "string"},
                                            "args": {"type": "object"}
                                        }
                                    }
                                ]
                            }
                        }
                    }
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "Resume accepted; chunks stream on the WebSocket",
                "schema": {
                    "type": "object",
                    "properties": {
                        "success": {"type": "boolean"},
                        "thread_id": {"type": "string"},
                        "message": {"type": "string"}
                    }
                }
            },
            "example": {
                "request": {
                    "method": "POST",
                    "url": "http://localhost:8000/api/thread/thread_abc123_1640995200000/resume",
                    "headers": {
                        "Content-Type": "application/json",
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    },
                    "body": {
                        "resume": {
                            "type": "accept",
                            "args": {
                                "action": "create_calendar_event",
                                "args": {
                                    "summary": "Team sync",
                                    "start_time": "2026-12-26T10:00:00",
                                    "end_time": "2026-12-26T10:30:00"
                                }
                            }
                        }
                    }
                },
                "response": {
                    "success": True,
                    "thread_id": "thread_abc123_1640995200000",
                    "message": "Thread thread_abc123_1640995200000 resumed"
                },
                "variants": {
                    "edit": {
                        "resume": {
                            "type": "edit",
                            "args": {
                                "action": "create_calendar_event",
                                "args": {
                                    "summary": "Team sync (moved)",
                                    "start_time": "2026-12-26T11:00:00",
                                    "end_time": "2026-12-26T11:30:00"
                                }
                            }
                        }
                    },
                    "response": {
                        "resume": {
                            "type": "response",
                            "args": "Please create it for tomorrow instead."
                        }
                    },
                    "ignore": {
                        "resume": {
                            "type": "ignore",
                            "args": None
                        }
                    }
                },
                "websocket_chunks": [
                    {
                        "thread_id": "thread_abc123_1640995200000",
                        "data": {
                            "approval_node": {
                                "ai_messages": [
                                    {
                                        "content": "Created the event 'Team sync'.",
                                        "type": "ai",
                                        "id": "msg_201"
                                    }
                                ]
                            }
                        }
                    }
                ]
            },
            "errors": {
                "404": "Thread not found or belongs to another user",
                "409": "Thread has no pending interrupt to resume",
                "422": "resume payload does not match the HumanResponse schema",
                "503": "Agent graph is not initialized"
            }
        },
        "POST /api/crons": {
            "description": "Create or update a cron job. Re-saving an existing name updates it in place.",
            "parameters": {
                "name": {
                    "type": "string",
                    "description": "Human readable cron name (unique)",
                    "required": True
                },
                "prompt": {
                    "type": "string",
                    "description": "Prompt sent to the agent on each run",
                    "required": True
                },
                "schedule": {
                    "type": "string",
                    "description": "Standard 5-field cron expression",
                    "required": True,
                    "example": "0 9 * * *"
                },
                "thread_id": {
                    "type": "string",
                    "description": "Thread id the cron is bound to (required). It is also used as "
                                   "the cron_id, so the cron and its thread stay aligned.",
                    "required": True,
                    "example": "cron_daily_tech_digest_1790520617"
                },
                "is_active": {
                    "type": "boolean",
                    "description": "Whether the cron should be scheduled",
                    "required": False,
                    "default": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "The saved cron record",
                "schema": {
                    "type": "object",
                    "properties": {
                        "cron_id": {"type": "string"},
                        "name": {"type": "string"},
                        "thread_id": {"type": "string"},
                        "prompt": {"type": "string"},
                        "schedule": {"type": "string"},
                        "is_active": {"type": "boolean"},
                        "created_at": {"type": "string", "format": "datetime"},
                        "next_run_at": {"type": "string", "format": "datetime"},
                        "last_run_at": {"type": "string", "format": "datetime"}
                    }
                }
            },
            "example": {
                "request": {
                    "method": "POST",
                    "url": "http://localhost:8000/api/crons",
                    "headers": {
                        "Content-Type": "application/json",
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    },
                    "body": {
                        "name": "Daily Tech Digest",
                        "prompt": "Summarize top tech news from HackerNews and Arxiv from the last 24 hours.",
                        "schedule": "0 9 * * *",
                        "thread_id": "cron_daily_tech_digest_1790520617",
                        "is_active": True
                    }
                },
                "response": {
                    "cron_id": "cron_daily_tech_digest_1790520617",
                    "name": "Daily Tech Digest",
                    "thread_id": "cron_daily_tech_digest_1790520617",
                    "prompt": "Summarize top tech news from HackerNews and Arxiv from the last 24 hours.",
                    "schedule": "0 9 * * *",
                    "is_active": True,
                    "created_at": "2026-10-24T09:10:00Z",
                    "next_run_at": "2026-10-25T09:00:00Z",
                    "last_run_at": None
                }
            }
        },
        "GET /api/crons": {
            "description": "List cron jobs, newest first",
            "parameters": {
                "active_only": {
                    "type": "boolean",
                    "description": "When true, only enabled crons are returned",
                    "required": False,
                    "default": False
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "Array of cron objects (single-element array when only one cron exists)",
                "schema": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "cron_id": {"type": "string"},
                            "name": {"type": "string"},
                            "thread_id": {"type": "string"},
                            "prompt": {"type": "string"},
                            "schedule": {"type": "string"},
                            "is_active": {"type": "boolean"},
                            "created_at": {"type": "string", "format": "datetime"},
                            "next_run_at": {"type": "string", "format": "datetime"},
                            "last_run_at": {"type": "string", "format": "datetime"}
                        }
                    }
                }
            },
            "example": {
                "request": {
                    "method": "GET",
                    "url": "http://localhost:8000/api/crons",
                    "headers": {
                        "Authorization": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                    }
                },
                "response": [
                    {
                        "cron_id": "cron_daily_tech_digest_1790520617",
                        "name": "Daily Tech Digest",
                        "thread_id": "cron_daily_tech_digest_1790520617",
                        "prompt": "Summarize top tech news from HackerNews and Arxiv from the last 24 hours.",
                        "schedule": "0 9 * * *",
                        "is_active": True,
                        "created_at": "2026-10-24T09:10:00Z",
                        "next_run_at": "2026-10-25T09:00:00Z",
                        "last_run_at": "2026-10-24T09:00:00Z"
                    }
                ]
            }
        },
        "GET /api/crons/{cron_id}": {
            "description": "Get a single cron by cron_id or thread_id",
            "parameters": {
                "cron_id": {
                    "type": "string",
                    "description": "Cron identifier (cron_id or thread_id)",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "The cron object, or 404 if not found"
            }
        },
        "PATCH /api/crons/{cron_id}": {
            "description": "Enable or disable a cron job (recomputes next_run_at when enabling)",
            "parameters": {
                "cron_id": {
                    "type": "string",
                    "description": "Cron identifier (cron_id or thread_id)",
                    "required": True
                },
                "is_active": {
                    "type": "boolean",
                    "description": "Desired active state",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "The updated cron object, or 404 if not found"
            }
        },
        "DELETE /api/crons/{cron_id}": {
            "description": "Delete a cron job by cron_id or thread_id",
            "parameters": {
                "cron_id": {
                    "type": "string",
                    "description": "Cron identifier (cron_id or thread_id)",
                    "required": True
                }
            },
            "headers": {
                "Authorization": {
                    "type": "string",
                    "description": "JWT Bearer token in format 'Bearer <token>'",
                    "required": True,
                    "example": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
                }
            },
            "response": {
                "type": "JSON",
                "description": "Deletion confirmation, or 404 if not found",
                "schema": {
                    "type": "object",
                    "properties": {
                        "success": {"type": "boolean"},
                        "cron_id": {"type": "string"}
                    }
                }
            }
        },
        "WebSocket /ws": {
            "description": "WebSocket endpoint for real-time communication with the AI agent (requires authentication)",
            "authentication": {
                "method": "query_parameter",
                "parameter": "token",
                "description": "JWT authentication token from /api/auth/login passed as query parameter",
                "example": "ws://localhost:8000/ws?token=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature"
            },
            "parameters": {
                "token": {
                    "type": "string",
                    "description": "JWT authentication token from /api/auth/login",
                    "required": True
                }
            },
            "connection": {
                "url": "ws://localhost:8000/ws?token={jwt_token}",
                "protocol": "WebSocket"
            },
            "message_format": {
                "type": "JSON",
                "schema": {
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "User message content. May be an empty string when an "
                                           "`audio` attachment is supplied, because the "
                                           "transcription becomes the user message."
                        },
                        "thread_id": {
                            "type": "string",
                            "description": "Thread ID for conversation context"
                        },
                        "image": {
                            "type": "object",
                            "description": "Optional image attachment. See the top-level "
                                           "`attachments` section.",
                            "properties": {
                                "filename": {"type": "string", "example": "photo.png"},
                                "mime_type": {"type": "string", "example": "image/png"},
                                "data": {
                                    "type": "string",
                                    "description": "Raw base64 bytes. Do NOT include a "
                                                   "`data:image/png;base64,` prefix."
                                }
                            },
                            "required": ["data"]
                        },
                        "document": {
                            "type": "object",
                            "description": "Optional document attachment (PDF, TXT, MD, DOC, DOCX, "
                                           "code, CSV, JSON, ...). Converted to page images "
                                           "server-side. See `attachments.document`.",
                            "properties": {
                                "filename": {"type": "string", "example": "q3-report.pdf"},
                                "mime_type": {"type": "string", "example": "application/pdf"},
                                "data": {
                                    "type": "string",
                                    "description": "Raw base64 bytes of the whole file."
                                }
                            },
                            "required": ["data"]
                        },
                        "audio": {
                            "type": "object",
                            "description": "Optional audio attachment. Transcribed with "
                                           "faster-whisper and the transcript REPLACES `message`. "
                                           "See `attachments.audio`.",
                            "properties": {
                                "filename": {"type": "string", "example": "recording.webm"},
                                "mime_type": {
                                    "type": "string",
                                    "example": "audio/webm;codecs=opus"
                                },
                                "data": {
                                    "type": "string",
                                    "description": "Base64 audio bytes. A `data:<mime>;base64,` "
                                                   "prefix is tolerated and stripped. Any format "
                                                   "ffmpeg can decode (webm/opus, wav, mp3, "
                                                   "ogg, m4a) works."
                                }
                            },
                            "required": ["data"]
                        }
                    },
                    "required": ["message"]
                },
                "client_notes": [
                    "Capture microphone audio client-side (MediaRecorder) and base64-encode the blob.",
                    "Prefer PNG or JPEG for `image`; every page of a `document` becomes one image.",
                    "Keep uploads reasonably small - each converted document page is sent to the "
                    "model as a separate image and consumes vision tokens.",
                    "Send one JSON text frame per turn; do not split the base64 across frames."
                ]
            },
            "response_format": {
                "type": "JSON",
                "schema": {
                    "type": "object",
                    "properties": {
                        "thread_id": {"type": "string"},
                        "data": {
                            "type": "object",
                            "description": "Workflow chunk data keyed by node name. Each node may hold "
                                           "`ai_messages`, `human_messages`, and `tool_messages` "
                                           "arrays."
                        }
                    }
                },
                "node_message_keys": {
                    "ai_messages": "AI replies with non-empty content, including usage_metadata",
                    "human_messages": "Messages sent by the user",
                    "tool_messages": "Results from UI-visible tools only: write_todos and screenshot"
                }
            },
            "example": {
                "connection": "WebSocket connection to ws://localhost:8000/ws?token=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJqb2huX2RvZSIsImV4cCI6MTY5OTk5OTk5OX0.example_signature",
                "send": {
                    "message": "What is the weather like today?",
                    "thread_id": "thread_abc123_1640995200000"
                },
                "send_with_image": {
                    "message": "What is in this picture?",
                    "thread_id": "thread_abc123_1640995200000",
                    "image": {
                        "filename": "photo.png",
                        "mime_type": "image/png",
                        "data": "iVBORw0KGgoAAAANSUhEUgAA...<base64, no data: prefix>"
                    }
                },
                "send_with_document": {
                    "message": "Summarize this report and list the action items.",
                    "thread_id": "thread_abc123_1640995200000",
                    "document": {
                        "filename": "q3-report.pdf",
                        "mime_type": "application/pdf",
                        "data": "JVBERi0xLjQKJcOkw7zDtsOf...<base64, no data: prefix>"
                    }
                },
                "send_with_audio": {
                    "message": "",
                    "thread_id": "thread_abc123_1640995200000",
                    "audio": {
                        "filename": "recording.webm",
                        "mime_type": "audio/webm;codecs=opus",
                        "data": "GkXfo59ChAAAAV...<base64, no data: prefix>"
                    }
                },
                "receive": [
                    {
                        "thread_id": "thread_abc123_1640995200000",
                        "data": {
                            "agent_node": {
                                "ai_messages": [
                                    {
                                        "content": "I'll help you check the weather. Let me search for current weather information.",
                                        "type": "ai",
                                        "id": "msg_123",
                                        "usage_metadata": {
                                            "total_tokens": 20,
                                            "input_tokens": 8,
                                            "output_tokens": 12
                                        }
                                    }
                                ]
                            }
                        }
                    },
                    {
                        "thread_id": "thread_abc123_1640995200000",
                        "data": {
                            "tool_node": {
                                "tool_messages": [
                                    {
                                        "content": "Updated todo list to [{'content': 'Check the weather forecast', 'status': 'in_progress'}, {'content': 'Recheck that the answer reached the user', 'status': 'pending'}]",
                                        "type": "tool",
                                        "id": "msg_124"
                                    }
                                ]
                            }
                        }
                    },
                    {
                        "thread_id": "thread_abc123_1640995200000",
                        "data": {
                            "tool_node": {
                                "tool_messages": [
                                    {
                                        "content": [
                                            {
                                                "type": "text",
                                                "text": "{\"success\": true, \"screenshot\": \"<image data omitted; attached as an image block>\", \"artifact_id\": \"2c0a71edf1c04d3e8ea5552dff7ed2b0\", \"url\": \"/artifacts/2c0a71edf1c04d3e8ea5552dff7ed2b0\", \"mime\": \"image/png\", \"size\": 60724}"
                                            },
                                            {
                                                "type": "image_url",
                                                "image_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...<truncated>"
                                            }
                                        ],
                                        "type": "tool",
                                        "id": "msg_125"
                                    }
                                ]
                            }
                        }
                    }
                ]
            }
        }
    },
    "attachments": {
        "description": "Images, documents and audio are all sent as extra top-level keys on the "
                       "same WebSocket JSON frame as `message` and `thread_id`. Each one is an "
                       "object shaped `{filename, mime_type, data}` where `data` is base64 of the "
                       "raw file bytes (no `data:` URI prefix). Only one attachment type per frame "
                       "is applied: audio is transcribed first, then either `image` or `document` "
                       "is attached to the message.",
        "common_envelope": {
            "filename": "Original file name (optional but recommended; drives document type detection).",
            "mime_type": "MIME type of the file (optional; also used for document type detection).",
            "data": "Base64-encoded raw bytes of the entire file. No data-URI prefix."
        },
        "image": {
            "frame_key": "image",
            "description": "A single image (photo, diagram, screenshot). Sent to the model as one "
                           "`image_url` content block alongside the text message. The declared "
                           "`mime_type` is not used - the server always wraps it as "
                           "`data:image/png;base64,<data>`, so PNG and JPEG bytes both work.",
            "server_flow": [
                "WebSocket frame read; `image.data` is taken as base64.",
                "prompt_func builds HumanMessage content: [image_url(data:image/png;base64,...), text]."
            ],
            "request": {
                "type": "WebSocket text frame",
                "body": {
                    "message": "What is in this picture?",
                    "thread_id": "thread_abc123_1640995200000",
                    "image": {
                        "filename": "photo.png",
                        "mime_type": "image/png",
                        "data": "iVBORw0KGgoAAAANSUhEUgAA...<base64, no data: prefix>"
                    }
                }
            },
            "resulting_human_message_content": [
                {"type": "image_url", "image_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."},
                {"type": "text", "text": "What is in this picture?"}
            ],
            "javascript_client_example": "const buf = await file.arrayBuffer();\nconst b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));\nws.send(JSON.stringify({ thread_id, message, image: { filename: file.name, mime_type: file.type, data: b64 } }));"
        },
        "document": {
            "frame_key": "document",
            "description": "A multi-page document (PDF, TXT, MD, DOC, DOCX, code, CSV, JSON, HTML, "
                           "YAML, ...). The server rasterises it to one PNG per page and sends every "
                           "page as a separate `image_url` block, so a 4-page PDF becomes four images "
                           "plus the text prompt.",
            "dispatch_rules": {
                "application/pdf or *.pdf": "pdf_to_images() - PyMuPDF rasterises each page at 2x zoom, "
                                            "then overlays 'Page N of M' and the filename.",
                "text/* MIME or known text extension": "text_to_images() - text is decoded and laid out on "
                                                       "A4-sized PNG pages with a filename header and page footer."
            },
            "supported_extensions": [".pdf", ".txt", ".md", ".markdown", ".rst", ".log", ".csv", ".tsv",
                                     ".json", ".xml", ".html", ".htm", ".yml", ".yaml", ".ini", ".cfg",
                                     ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".go",
                                     ".rs", ".sh", ".bat", ".ps1", ".sql", ".doc", ".docx"],
            "server_flow": [
                "Document is decoded from base64 and dispatched by MIME type / extension.",
                "PDF -> pdf_to_images(); everything else -> text_to_images().",
                "Returns [{page: 1, image: '<base64 png>'}, ...].",
                "prompt_func adds one image_url block per page, followed by the text block."
            ],
            "request": {
                "type": "WebSocket text frame",
                "body": {
                    "message": "Summarize this report and list the action items.",
                    "thread_id": "thread_abc123_1640995200000",
                    "document": {
                        "filename": "q3-report.pdf",
                        "mime_type": "application/pdf",
                        "data": "JVBERi0xLjQKJcOkw7zDtsOf...<base64, no data: prefix>"
                    }
                }
            },
            "resulting_human_message_content": [
                {"type": "image_url", "image_url": "data:image/png;base64,<page 1 png>"},
                {"type": "image_url", "image_url": "data:image/png;base64,<page 2 png>"},
                {"type": "text", "text": "Summarize this report and list the action items."}
            ],
            "rendering_tip": "Because each page is an image, long documents cost vision tokens per "
                             "page. Pre-trim large PDFs or send only the pages you need."
        },
        "audio": {
            "frame_key": "audio",
            "description": "A voice recording. The server transcribes it locally with "
                           "faster-whisper and the transcript REPLACES the `message` text - so "
                           "`message` may be an empty string (or omitted) when sending audio.",
            "server_flow": [
                "Base64 audio is decoded (an optional `data:<mime>;base64,` prefix is stripped).",
                "audio_to_text() transcribes via faster-whisper (model from WHISPER_MODEL, default 'base').",
                "The transcript becomes the user message; the workflow runs exactly as for typed text."
            ],
            "accepted_formats": "Any container/codec faster-whisper's decoder can read after writing to a "
                                "temp file - e.g. webm/opus (MediaRecorder default), wav, mp3, ogg, m4a.",
            "notes": [
                "Audio takes precedence over `message`: any text in `message` is overwritten.",
                "Transcription failures are logged and the original `message` is used instead."
            ],
            "request": {
                "type": "WebSocket text frame",
                "body": {
                    "message": "",
                    "thread_id": "thread_abc123_1640995200000",
                    "audio": {
                        "filename": "recording.webm",
                        "mime_type": "audio/webm;codecs=opus",
                        "data": "GkXfo59ChAAAAV...<base64, no data: prefix>"
                    }
                }
            },
            "javascript_client_example": "const rec = new MediaRecorder(stream);\nconst chunks = [];\nrec.ondataavailable = e => chunks.push(e.data);\nrec.onstop = async () => {\n  const blob = new Blob(chunks, { type: 'audio/webm' });\n  const buf = await blob.arrayBuffer();\n  const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));\n  ws.send(JSON.stringify({ thread_id, message: '', audio: { filename: 'recording.webm', mime_type: blob.type, data: b64 } }));\n};\nrec.start();"
        },
        "response_direction": {
            "description": "Attachments are inbound only. The server never returns user-uploaded "
                           "audio or documents; the only outbound image is the `screenshot` tool "
                           "result, which arrives as an `image_url` block in a `tool_messages` entry."
        }
    },
    "tool_responses": {
        "description": "Sample tool results as they appear in `tool_messages`. Only `write_todos` "
                       "and `screenshot` results are delivered to clients; every other tool message "
                       "stays inside the agent loop.",
        "visible_tools": ["write_todos", "screenshot"],
        "message_shape": {
            "content": "string for write_todos, list of content blocks for screenshot",
            "type": "\"tool\"",
            "id": "message id, e.g. msg_125"
        },
        "examples": {
            "write_todos": {
                "description": "Plain-text confirmation that the agent's TODO list was replaced. "
                               "`content` is a string.",
                "response": {
                    "content": "Updated todo list to [{'content': 'Create a detailed list of pending tasks', 'status': 'completed'}, {'content': 'Check the weather forecast', 'status': 'in_progress'}, {'content': 'Recheck that the answer reached the user', 'status': 'pending'}]",
                    "type": "tool",
                    "id": "msg_124"
                }
            },
            "screenshot": {
                "description": "Page screenshot returned by the MCP `screenshot` tool. The raw base64 "
                               "is moved out of the text and into an `image_url` block, so `content` "
                               "is a list. The text block still carries the tool's original JSON "
                               "(success flag, artifact id, URL, MIME type, byte size) with the "
                               "`screenshot` value replaced by a placeholder. Render the "
                               "`image_url` block directly in an <img> tag.",
                "raw_tool_output": {
                    "success": True,
                    "screenshot": "<base64 image data>",
                    "artifact_id": "2c0a71edf1c04d3e8ea5552dff7ed2b0",
                    "url": "/artifacts/2c0a71edf1c04d3e8ea5552dff7ed2b0",
                    "mime": "image/png",
                    "size": 60724
                },
                "response": {
                    "content": [
                        {
                            "type": "text",
                            "text": "{\"success\": true, \"screenshot\": \"<image data omitted; attached as an image block>\", \"artifact_id\": \"2c0a71edf1c04d3e8ea5552dff7ed2b0\", \"url\": \"/artifacts/2c0a71edf1c04d3e8ea5552dff7ed2b0\", \"mime\": \"image/png\", \"size\": 60724}"
                        },
                        {
                            "type": "image_url",
                            "image_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...<truncated>"
                        }
                    ],
                    "type": "tool",
                    "id": "msg_125"
                },
                "rendering_tip": "Iterate `content`; render blocks with type \"text\" as text and "
                                 "blocks with type \"image_url\" as <img src={block.image_url}>. "
                                 "Do not assume `content` is a string for tool messages."
            }
        }
    },
    "websocket_client_features": {
        "description": "Features available in the web client interface",
        "capabilities": [
            "Real-time messaging with AI agent",
            "Thread-based conversation management",
            "Message history viewing",
            "Thread creation and deletion",
            "Token usage tracking",
            "Auto-reconnection handling",
            "Image attachments (sent as an `image` object on the message frame)",
            "Document attachments - PDF/TXT/MD/DOC/DOCX converted to page images (`document` object)",
            "Voice input - audio transcribed with faster-whisper (`audio` object)"
        ],
        "ui_components": {
            "thread_selector": "Dropdown to select existing threads or create new ones",
            "message_input": "Text input for sending messages to the AI agent",
            "message_display": "Formatted display of conversation history",
            "connection_controls": "Buttons for connect/disconnect functionality",
            "thread_management": "Buttons for creating and deleting threads"
        }
    },
    "error_responses": {
        "400": {
            "description": "Bad Request - Invalid input parameters",
            "example": {
                "error": "Invalid thread_id format"
            }
        },
        "409": {
            "description": "Conflict - Username taken, email already registered, "
                           "resource belongs to another user, or a resume was attempted "
                           "with no pending interrupt",
            "example": {
                "detail": "Thread has no pending interrupt to resume"
            }
        },
        "404": {
            "description": "Not Found - Resource does not exist",
            "example": {
                "detail": "Thread not found"
            }
        },
        "422": {
            "description": "Unprocessable Entity - request body failed validation "
                           "(e.g. resume does not match the HumanResponse schema)",
            "example": {
                "detail": [
                    {
                        "loc": ["body", "resume", "type"],
                        "msg": "Input should be 'accept', 'ignore', 'response' or 'edit'",
                        "type": "literal_error"
                    }
                ]
            }
        },
        "503": {
            "description": "Service Unavailable - the agent graph is not initialized",
            "example": {
                "detail": "Agent graph is not initialized"
            }
        },
        "500": {
            "description": "Internal Server Error",
            "example": {
                "detail": "Database connection failed"
            }
        }
    }
}
