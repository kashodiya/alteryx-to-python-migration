
#!/usr/bin/env python3
"""
Demo script showing how to use the Alteryx Migration System
"""

from alteryx_migration_system import AlteryxMigrationSystem
import json

def main():
    print("=== Alteryx to Python Migration System Demo ===\n")
    
    # Initialize the migration system
    migration_system = AlteryxMigrationSystem()
    
    # Path to our example workflow
    workflow_path = "example_workflow.yxmd"
    
    print("1. Analyzing Alteryx workflow...")
    try:
        # Analyze the workflow first
        analysis = migration_system.analyze_workflow(workflow_path)
        print("Workflow Analysis Results:")
        print(json.dumps(analysis, indent=2))
        print()
        
        print("2. Migrating workflow to Python...")
        # Migrate the workflow
        python_code = migration_system.migrate_workflow(workflow_path, "migrated_workflow.py")
        
        print("3. Generated Python Code:")
        print("=" * 60)
        print(python_code)
        print("=" * 60)
        print()
        
        print("4. Migration completed successfully!")
        print(f"   - Python code saved to: migrated_workflow.py")
        print(f"   - Total nodes processed: {analysis['total_nodes']}")
        print(f"   - Supported tools: {analysis['supported_tools']}")
        print(f"   - Unsupported tools: {analysis['unsupported_tools']}")
        print(f"   - Complexity level: {analysis['complexity_level']}")
        
    except FileNotFoundError:
        print(f"Error: Workflow file not found: {workflow_path}")
    except Exception as e:
        print(f"Error during migration: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

