#!/usr/bin/env python3
"""
Script to automatically generate docker-compose.yaml file
by scanning connectors, agents, and processors folders.
"""

import os
import yaml
from pathlib import Path

def find_dockerfiles(base_dir, folder_type):
    """
    Scan a folder type (connectors/agents/processors) for Dockerfiles.
    Returns a list of tuples: (service_name, relative_path)
    """
    services = []
    folder_path = Path(base_dir) / folder_type

    if not folder_path.exists():
        return services

    # Iterate through subdirectories
    for subdir in folder_path.iterdir():
        if subdir.is_dir():
            dockerfile = subdir / "Dockerfile"
            if dockerfile.exists():
                service_name = f"{folder_type[:-1]}-{subdir.name}"  # Remove trailing 's'
                relative_path = f"./{folder_type}/{subdir.name}"
                services.append((service_name, relative_path))

    return services

def generate_docker_compose():
    """Generate the complete docker-compose.yaml configuration."""
    base_dir = Path(__file__).parent

    # Initialize docker-compose structure
    compose = {
        'version': '3.8',
        'services': {},
        'volumes': {
            'mongodb_data': None,
            'neo4j_data': None,
            'neo4j_logs': None,
            'kafka_data': None,
            'zookeeper_data': None,
            'zookeeper_logs': None,
        },
        'networks': {
            'eventhub': {
                'driver': 'bridge'
            }
        }
    }

    # Add Kafka and Zookeeper services
    compose['services']['zookeeper'] = {
        'image': 'confluentinc/cp-zookeeper:7.0.1',
        'container_name': 'zookeeper',
        'environment': {
            'ZOOKEEPER_CLIENT_PORT': 2181,
            'ZOOKEEPER_TICK_TIME': 2000
        },
        'volumes': [
            'zookeeper_data:/var/lib/zookeeper/data',
            'zookeeper_logs:/var/lib/zookeeper/log'
        ],
        'networks': ['eventhub']
    }

    compose['services']['kafka'] = {
        'image': 'confluentinc/cp-kafka:7.0.1',
        'container_name': 'kafka',
        'depends_on': ['zookeeper'],
        'ports': [
            '9092:9092',
            '9093:9093'
        ],
        'environment': {
            'KAFKA_BROKER_ID': 1,
            'KAFKA_ZOOKEEPER_CONNECT': 'zookeeper:2181',
            'KAFKA_ADVERTISED_LISTENERS': 'PLAINTEXT://kafka:9092,PLAINTEXT_HOST://localhost:9093',
            'KAFKA_LISTENER_SECURITY_PROTOCOL_MAP': 'PLAINTEXT:PLAINTEXT,PLAINTEXT_HOST:PLAINTEXT',
            'KAFKA_INTER_BROKER_LISTENER_NAME': 'PLAINTEXT',
            'KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR': 1,
            'KAFKA_AUTO_CREATE_TOPICS_ENABLE': 'true'
        },
        'volumes': [
            'kafka_data:/var/lib/kafka/data'
        ],
        'networks': ['eventhub']
    }

    # Add Kafka topic initialization service
    compose['services']['kafka-init'] = {
        'image': 'confluentinc/cp-kafka:7.0.1',
        'container_name': 'kafka-init',
        'depends_on': ['kafka'],
        'entrypoint': ['/bin/bash', '-c'],
        'command': [
            """
            echo 'Waiting for Kafka to be ready...'
            cub kafka-ready -b kafka:9092 1 30
            echo 'Creating topic event.default...'
            kafka-topics --create --if-not-exists --bootstrap-server kafka:9092 --topic event.default --partitions 3 --replication-factor 1
            echo 'Topic created successfully!'
            """
        ],
        'networks': ['eventhub']
    }

    # Add MongoDB service
    compose['services']['mongodb'] = {
        'image': 'mongo:latest',
        'container_name': 'mongodb',
        'ports': ['27017:27017'],
        'environment': {
            'MONGO_INITDB_ROOT_USERNAME': 'admin',
            'MONGO_INITDB_ROOT_PASSWORD': 'admin123',
            'MONGO_INITDB_DATABASE': 'eventhub'
        },
        'volumes': [
            './.volumes/mongodb:/data/db'
        ],
        'networks': ['eventhub']
    }

    # Add Neo4j service
    compose['services']['neo4j'] = {
        'image': 'neo4j:latest',
        'container_name': 'neo4j',
        'ports': [
            '7474:7474',  # HTTP
            '7687:7687'   # Bolt
        ],
        'environment': {
            'NEO4J_AUTH': 'neo4j/password123',
            'NEO4J_dbms_memory_pagecache_size': '512M',
            'NEO4J_dbms_memory_heap_initial__size': '512M',
            'NEO4J_dbms_memory_heap_max__size': '1G'
        },
        'volumes': [
            './.volumes/neo4j/data:/data',
            './.volumes/neo4j/logs:/logs'
        ],
        'networks': ['eventhub']
    }

    # Scan and add services from connectors, agents, and processors
    for folder_type in ['connectors', 'agents', 'processors']:
        services = find_dockerfiles(base_dir, folder_type)

        for service_name, build_path in services:
            compose['services'][service_name] = {
                'container_name': service_name,
                'build': {
                    'context': build_path,
                    'dockerfile': 'Dockerfile'
                },
                'depends_on': ['kafka', 'mongodb', 'neo4j'],
                'environment': {
                    'KAFKA_BOOTSTRAP_SERVERS': 'kafka:9092',
                    'MONGODB_URI': 'mongodb://admin:admin123@mongodb:27017/eventhub?authSource=admin',
                    'NEO4J_URI': 'bolt://neo4j:7687',
                    'NEO4J_USER': 'neo4j',
                    'NEO4J_PASSWORD': 'password123'
                },
                'networks': ['eventhub'],
                'restart': 'unless-stopped'
            }

    return compose

def main():
    """Main function to generate and write docker-compose.yaml."""
    print("Scanning folders for Dockerfiles...")

    compose_config = generate_docker_compose()

    # Count services by type
    connectors = [s for s in compose_config['services'].keys() if s.startswith('connector-')]
    agents = [s for s in compose_config['services'].keys() if s.startswith('agent-')]
    processors = [s for s in compose_config['services'].keys() if s.startswith('processor-')]

    print(f"Found:")
    print(f"  - {len(connectors)} connector(s): {', '.join(connectors)}")
    print(f"  - {len(agents)} agent(s): {', '.join(agents)}")
    print(f"  - {len(processors)} processor(s): {', '.join(processors)}")
    print(f"  - Infrastructure: kafka, zookeeper, mongodb, neo4j")

    # Write docker-compose.yaml
    output_path = Path(__file__).parent / 'docker-compose.yaml'

    with open(output_path, 'w') as f:
        yaml.dump(compose_config, f, default_flow_style=False, sort_keys=False, indent=2)

    print(f"\nGenerated docker-compose.yaml successfully!")
    print(f"Location: {output_path}")
    print("\nTo start all services, run:")
    print("  docker-compose up --build -d")
    print("\nTo view logs:")
    print("  docker-compose logs -f")
    print("\nTo stop all services:")
    print("  docker-compose down")

if __name__ == '__main__':
    main()
