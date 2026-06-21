# LangGraph SelfPA Agent Reading Guide

Welcome to the SelfPA codebase! This guide provides a structured sequence for reading and understanding the project's architecture, allowing you to build a clear mental map of how the agent operates.

The agent consists of two distinct execution modes coexisting in a single LangGraph state workflow:
1. **WORKFLOW Mode**: Generates a full plan upfront, executes it sequentially, and validates progress step-by-step with automatic recovery.
2. **COMPUTER_USE Mode**: Runs an iterative **Observe ➔ Reason ➔ Act** loop for desktop and application control tasks.

---

## 🗺️ Architectural Map

```mermaid
graph TD
    Start([User Input Goal]) --> Router[router.py<br>Router Node]
    Router --> Route{Route Choice}
    
    %% Workflow path
    Route -->|mode='WORKFLOW'| Planner[planner.py<br>Planner Node]
    Planner --> ExecWF[executor.py<br>Executor Node]
    ExecWF --> ValWF[validator.py<br>Validator Node]
    ValWF --> RecWF{Validation OK?}
    RecWF -->|YES| NextWF{More Steps?}
    NextWF -->|YES| ExecWF
    NextWF -->|NO| RespGen[response_generator.py<br>Response Generator]
    RecWF -->|NO| Recovery[recovery.py<br>Recovery Node]
    Recovery -->|Retry Step| ExecWF
    Recovery -->|Fail / Give Up| RespGen
    
    %% Computer-use path
    Route -->|mode='COMPUTER_USE'| Observer[observer.py<br>Observer Node]
    Observer --> Reasoner[reasoner.py<br>Reasoner Node]
    Reasoner --> ExecCU[executor.py<br>Executor Node]
    ExecCU --> ValCU[validator.py<br>Validator Node]
    ValCU --> GoalChecker[goal_checker.py<br>Goal Checker Node]
    GoalChecker --> Check{Goal Achieved?}
    Check -->|YES| RespGen
    Check -->|NO| CheckL{Max Iterations?}
    CheckL -->|YES| RespGen
    CheckL -->|NO| Observer
    
    RespGen --> End([Response to User])
```

---

## 🔁 App Flow & State Transition Lifecycle

The table below traces how the global `AgentState` mutable object is updated as control passes through the different stages of the application:

| Node Name | Input State Parameters Used | Output State Parameters Modified | Primary Logic / Outcome |
| :--- | :--- | :--- | :--- |
| **`router`** | `goal` | `mode`, `request_type` | Classifies request type. Conversational prompts route as `NO_TOOL`. |
| **`planner`** | `goal`, `request_type` | `plan`, `current_step`, `status` | Formulates plan steps list upfront if `mode='WORKFLOW'`. |
| **`observer`** | `iteration_count`, `observations` | `observations`, `iteration_count` | Appends active application name, focus node and accessibility UI tree data. |
| **`reasoner`** | `goal`, `observations`, `action_history` | `plan`, `current_step`, `status` | Formulates exactly **one next action** dynamically and writes it to `plan[0]`. |
| **`executor`** | `plan`, `current_step`, `artifacts` | `executed_steps`, `artifacts` | Executes the step at index `current_step` using the requested tool. |
| **`validator`** | `executed_steps`, `current_step` | `status`, `validation_error` | Performs environment verification checks to confirm action success. |
| **`recovery`** | `validation_error`, `retry_count` | `status`, `current_step`, `retry_count` | Evaluates retry policies or skips if conditions are already satisfied. |
| **`goal_checker`** | `executed_steps`, `observations` | `action_history`, `status`, `goal_status`, `artifacts` | Appends validation results to action history. Declares loop finished or routes back. |
| **`response_generator`** | `goal`, `artifacts`, `recovery_reason` | `final_response` | Generates a natural language response summarizing the outcomes. |

---

## 🛠️ MacTool Orchestrator Fallback Mechanics

For computer-use control and system automation, the agent calls the unified `MacTool` (`tools/mac_tool.py`). The planner/reasoner does not need to know *how* to perform actions; it requests a high-level command (e.g. `open_app`), and the tool handles it using a ranked fallback hierarchy:

```mermaid
graph TD
    Action[MacTool Action Call] --> Type{Action Type}
    
    Type -->|open_app| Op1[1. Native Command: 'open -a']
    Op1 -->|Success| R1[Return Result]
    Op1 -->|Fail| Op2[2. AppleScript osascript]
    Op2 -->|Success| R1
    Op2 -->|Fail| Op3[3. Accessibility AppKit check]
    Op3 -->|Success| R1
    Op3 -->|Fail| Op4[4. Vision Fallback placeholder]
    Op4 --> R1
    
    Type -->|close_app| Cl1[1. AppleScript: 'tell app to quit']
    Cl1 -->|Success| R1
    Cl1 -->|Fail| Cl2[2. Native Command: 'pkill -x']
    Cl2 -->|Success| R1
    Cl2 -->|Fail| Cl3[3. Vision Fallback placeholder]
    Cl3 --> R1
    
    Type -->|activate_app| Ac1[1. AppleScript: 'tell app to activate']
    Ac1 -->|Success| R1
    Ac1 -->|Fail| Ac2[2. Accessibility AppKit activate]
    Ac2 -->|Success| R1
    Ac2 -->|Fail| Ac3[3. Vision Fallback placeholder]
    Ac3 --> R1
    
    Type -->|open_url| Ur1[1. AppleScript context route]
    Ur1 -->|Success| R1
    Ur1 -->|Fail| Ur2[2. Native Command: 'open url']
    Ur2 -->|Success| R1
    Ur2 -->|Fail| Ur3[3. Vision Fallback placeholder]
    Ur3 --> R1

    Type -->|Accessibility actions| Acc1[1. Accessibility Tool PyObjC bindings]
    Acc1 -->|Success| R1
    Acc1 -->|Fail| Acc2[2. Vision Fallback placeholder]
    Acc2 --> R1
```

---

## 📖 Step-by-Step Reading Sequence

To map the codebase in your mind, read the files in the following order:

### Step 1: The Data Schema — [state.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/state.py)
Start here to understand the shared memory state (`AgentState`) passed between all nodes. Pay attention to:
- The `PlanStep` definition and the supported `ActionType` catalog.
- The computer-use state tracking fields (`observations`, `action_history`, `goal_status`, `iteration_count`).
- How `print_debug_info` extracts these state values to visualize live execution details.

### Step 2: The Workflow Blueprint — [graph.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/graph.py)
This is the main compiler of the LangGraph application. It registers all processing nodes and routes state transitions. Observe:
- How `route_after_router` splits the execution path based on the chosen mode.
- How `route_after_validator` behaves differently in `WORKFLOW` vs `COMPUTER_USE` modes.
- The feedback loop configuration from `goal_checker` back to `observer`.

### Step 3: The Path Selector — [router.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/router.py)
Understand how the agent decides which execution strategy to apply.
- The router invokes the LLM with the goal to determine the `mode` (`WORKFLOW` vs `COMPUTER_USE`) and `request_type` (`TOOL` vs conversational `NO_TOOL`).

---

### Step 4a: Understanding WORKFLOW Mode
If the router chooses `WORKFLOW`, read these files to follow the sequential execution path:
1. **[planner.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/planner.py)**: Formulates a plan of multiple steps upfront. It has an internal validation loop to prevent bad paths.
2. **[executor.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/executor.py)**: executes the current step in the plan. It routes tasks to filesystem tools, Playwright browser tools, or terminal tools.
3. **[validator.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/validator.py)**: Inspects the environment to verify if the executed action actually succeeded.
4. **[recovery.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/recovery.py)**: Handles retrying failed steps or skipping redundant ones.

---

### Step 4b: Understanding COMPUTER_USE Mode
If the router chooses `COMPUTER_USE`, follow the files implementing the iterative feedback loop:
1. **[observer.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/observer.py)**: Gathers active app focus details and UI tree data via macOS bindings, appending them to observations.
2. **[reasoner.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/reasoner.py)**: Looks at history and the latest observation to output **exactly one** next step (without planning upfront).
3. **[executor.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/executor.py) & [validator.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/validator.py)**: Shared nodes that execute and validate the reasoner's single action.
4. **[goal_checker.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/goal_checker.py)**: Verifies if the goal has been accomplished, records execution outcomes, and updates the loop status.

---

### Step 5: System Interactions — Underlying Tools
Once you understand the nodes, read the tools in `tools/` that do the heavy lifting:
- **[tools/mac_tool.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/tools/mac_tool.py)**: The unified entry point for all macOS actions. Read its ranked fallback mechanisms (Native Command ➔ AppleScript ➔ Accessibility API ➔ Vision).
- **[tools/accessibility_tool.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/tools/accessibility_tool.py)**: Traverses AppKit accessibility APIs using PyObjC bindings to search, click, type, and inspect elements.
- **[tools/applescript_tool.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/tools/applescript_tool.py)**: Deterministic fallback executing AppleScript via `osascript`.
- **[tools/file_tool.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/tools/file_tool.py) & [tools/terminal_tool.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/tools/terminal_tool.py)**: Basic OS command executions.

### Step 6: The User Interface — [main.py](file:///Users/saurabh/Downloads/Projects_ML/SelfPA/main.py)
Finally, read `main.py` to see how the agent wraps everything inside a terminal CLI, accepts goals from standard input, and streams live node execution states to the console.
