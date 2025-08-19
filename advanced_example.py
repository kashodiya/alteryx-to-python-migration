
#!/usr/bin/env python3
"""
Advanced example showing how to extend the Alteryx Migration System
for custom tools and complex workflows
"""

from alteryx_migration_system import AlteryxMigrationSystem, PythonCodeGenerator, WorkflowNode, AlteryxParser
from typing import List
import json

class ExtendedPythonCodeGenerator(PythonCodeGenerator):
    """Extended code generator with additional tool support"""
    
    def __init__(self):
        super().__init__()
        # Add custom tool mappings
        self.tool_mappings.update({
            'AlteryxBasePluginsGui.CrossTab.CrossTab': self._generate_crosstab,
            'AlteryxBasePluginsGui.Transpose.Transpose': self._generate_transpose,
            'AlteryxBasePluginsGui.Sample.Sample': self._generate_sample,
            'AlteryxBasePluginsGui.Unique.Unique': self._generate_unique,
            'AlteryxBasePluginsGui.RecordID.RecordID': self._generate_record_id,
        })
    
    def _generate_crosstab(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for CrossTab tool (pivot table)"""
        if not dependencies:
            return "# CrossTab tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# CrossTab (Pivot Table)\n"
        code += f"df_{node.tool_id} = {input_df}.pivot_table(\n"
        code += f"    index='row_field',  # Specify row field\n"
        code += f"    columns='column_field',  # Specify column field\n"
        code += f"    values='value_field',  # Specify value field\n"
        code += f"    aggfunc='sum'  # Specify aggregation function\n"
        code += f").reset_index()"
        
        return code
    
    def _generate_transpose(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Transpose tool"""
        if not dependencies:
            return "# Transpose tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Transpose data\n"
        code += f"df_{node.tool_id} = {input_df}.T  # Transpose rows and columns\n"
        code += f"df_{node.tool_id}.columns = df_{node.tool_id}.iloc[0]  # Set column names from first row\n"
        code += f"df_{node.tool_id} = df_{node.tool_id}[1:].reset_index(drop=True)  # Remove first row"
        
        return code
    
    def _generate_sample(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Sample tool"""
        if not dependencies:
            return "# Sample tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Sample data\n"
        code += f"df_{node.tool_id} = {input_df}.sample(n=1000, random_state=42)  # Adjust sample size as needed"
        
        return code
    
    def _generate_unique(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Unique tool"""
        if not dependencies:
            return "# Unique tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Remove duplicates\n"
        code += f"df_{node.tool_id} = {input_df}.drop_duplicates()  # Specify subset=['col1', 'col2'] for specific columns"
        
        return code
    
    def _generate_record_id(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for RecordID tool"""
        if not dependencies:
            return "# RecordID tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Add Record ID\n"
        code += f"df_{node.tool_id} = {input_df}.copy()\n"
        code += f"df_{node.tool_id}['RecordID'] = range(1, len(df_{node.tool_id}) + 1)"
        
        return code


class AdvancedMigrationSystem(AlteryxMigrationSystem):
    """Advanced migration system with enhanced features"""
    
    def __init__(self):
        super().__init__()
        self.generator = ExtendedPythonCodeGenerator()
    
    def generate_migration_report(self, workflow_path: str) -> dict:
        """Generate a comprehensive migration report"""
        analysis = self.analyze_workflow(workflow_path)
        
        # Parse workflow for detailed analysis
        self.parser = AlteryxParser(workflow_path)
        parsed_workflow = self.parser.parse()
        
        # Identify potential issues
        issues = []
        recommendations = []
        
        for node in parsed_workflow['nodes']:
            plugin = node.plugin
            
            # Check for unsupported tools
            if plugin not in self.generator.tool_mappings:
                issues.append(f"Unsupported tool: {plugin.split('.')[-1]} (Node {node.tool_id})")
                recommendations.append(f"Manual conversion needed for {plugin.split('.')[-1]} tool")
            
            # Check for complex configurations
            if 'formula' in plugin.lower():
                issues.append(f"Formula tool may need manual review (Node {node.tool_id})")
                recommendations.append("Review generated formula logic for accuracy")
        
        # Estimate migration effort
        complexity_score = analysis['complexity_score']
        if complexity_score < 10:
            effort = "Low (1-2 hours)"
        elif complexity_score < 25:
            effort = "Medium (4-8 hours)"
        else:
            effort = "High (1-2 days)"
        
        return {
            'analysis': analysis,
            'issues': issues,
            'recommendations': recommendations,
            'estimated_effort': effort,
            'migration_feasibility': 'High' if len(issues) < 3 else 'Medium' if len(issues) < 6 else 'Low'
        }
    
    def batch_migrate(self, workflow_paths: List[str], output_dir: str = "migrated_workflows"):
        """Migrate multiple workflows in batch"""
        from pathlib import Path
        
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        results = []
        
        for workflow_path in workflow_paths:
            try:
                workflow_name = Path(workflow_path).stem
                output_file = output_path / f"{workflow_name}.py"
                
                # Generate migration report
                report = self.generate_migration_report(workflow_path)
                
                # Migrate workflow
                python_code = self.migrate_workflow(workflow_path, str(output_file))
                
                results.append({
                    'workflow': workflow_path,
                    'output': str(output_file),
                    'status': 'success',
                    'report': report
                })
                
                print(f"✅ Migrated: {workflow_path} → {output_file}")
                
            except Exception as e:
                results.append({
                    'workflow': workflow_path,
                    'status': 'error',
                    'error': str(e)
                })
                print(f"❌ Failed: {workflow_path} - {e}")
        
        # Save batch report
        report_file = output_path / "migration_report.json"
        with open(report_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        print(f"\n📊 Batch migration completed. Report saved to: {report_file}")
        return results


def demo_advanced_features():
    """Demonstrate advanced migration features"""
    print("=== Advanced Alteryx Migration System Demo ===\n")
    
    # Initialize advanced system
    advanced_system = AdvancedMigrationSystem()
    
    # Generate detailed migration report
    print("1. Generating detailed migration report...")
    try:
        report = advanced_system.generate_migration_report("example_workflow.yxmd")
        
        print("Migration Report:")
        print(f"  Feasibility: {report['migration_feasibility']}")
        print(f"  Estimated Effort: {report['estimated_effort']}")
        print(f"  Issues Found: {len(report['issues'])}")
        print(f"  Recommendations: {len(report['recommendations'])}")
        
        if report['issues']:
            print("\n  Issues:")
            for issue in report['issues']:
                print(f"    - {issue}")
        
        if report['recommendations']:
            print("\n  Recommendations:")
            for rec in report['recommendations']:
                print(f"    - {rec}")
        
        print()
        
    except Exception as e:
        print(f"Error generating report: {e}")
    
    # Demonstrate batch migration
    print("2. Demonstrating batch migration...")
    try:
        workflows = ["example_workflow.yxmd"]  # Add more workflows here
        results = advanced_system.batch_migrate(workflows, "batch_output")
        
        print(f"Batch migration completed: {len(results)} workflows processed")
        
    except Exception as e:
        print(f"Error in batch migration: {e}")


if __name__ == "__main__":
    demo_advanced_features()


