from crewai import Crew
from agents.monitor_agent2 import monitor_agent_v2, data_loading_task, detection_task, learning_task
from agents.orchestrator_agent2 import orchestrator_agent_v2, validation_task


def main():
    crew = Crew(
        agents=[monitor_agent_v2, orchestrator_agent_v2],
        tasks=[data_loading_task, detection_task, validation_task],
        verbose=False,
    )
    return crew.kickoff()


if __name__ == "__main__":
    main()
