#!/usr/bin/env python3
"""
Alteryx to Python Migration System

This system parses Alteryx workflow files (.yxmd) and converts them to equivalent Python code.
It provides a framework for migrating existing Alteryx workflows to pure Python implementations.
"""

import xml.etree.ElementTree as ET
import json
import pandas as pd
import requests
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import re


@dataclass
class WorkflowNode:
    """Represents a single node in an Alteryx workflow"""
    tool_id: str
    plugin: str
    position: tuple
    properties: Dict[str, Any]
    engine_settings: Dict[str, Any]


class AlteryxParser:
    """Parses Alteryx XML workflow files"""
    
    def __init__(self, workflow_path: str):
        self.workflow_path = Path(workflow_path)
        self.tree = None
        self.nodes = []
        self.connections = []
        
    def parse(self) -> Dict[str, Any]:
        """Parse the Alteryx workflow XML file"""
        try:
            self.tree = ET.parse(self.workflow_path)
            root = self.tree.getroot()
            
            # Parse nodes
            nodes_element = root.find('Nodes')
            if nodes_element is not None:
                for node in nodes_element.findall('Node'):
                    self.nodes.append(self._parse_node(node))
            
            # Parse connections
            connections_element = root.find('Connections')
            if connections_element is not None:
                for connection in connections_element.findall('Connection'):
                    self.connections.append(self._parse_connection(connection))
                    
            return {
                'nodes': self.nodes,
                'connections': self.connections,
                'metadata': self._extract_metadata(root)
            }
            
        except ET.ParseError as e:
            raise ValueError(f"Invalid XML in workflow file: {e}")
    
    def _parse_node(self, node_element) -> WorkflowNode:
        """Parse a single node element"""
        tool_id = node_element.get('ToolID')
        
        # Parse GUI settings
        gui_settings = node_element.find('GuiSettings')
        plugin = gui_settings.get('Plugin') if gui_settings is not None else ''
        position_elem = gui_settings.find('Position') if gui_settings is not None else None
        position = (
            int(position_elem.get('x', 0)),
            int(position_elem.get('y', 0))
        ) if position_elem is not None else (0, 0)
        
        # Parse properties
        properties = {}
        props_element = node_element.find('Properties')
        if props_element is not None:
            properties = self._parse_properties(props_element)
        
        # Parse engine settings
        engine_settings = {}
        engine_elem = node_element.find('EngineSettings')
        if engine_elem is not None:
            engine_settings = dict(engine_elem.attrib)
            
        return WorkflowNode(
            tool_id=tool_id,
            plugin=plugin,
            position=position,
            properties=properties,
            engine_settings=engine_settings
        )
    
    def _parse_properties(self, props_element) -> Dict[str, Any]:
        """Parse properties element recursively"""
        properties = {}
        
        for child in props_element:
            if child.tag == 'Configuration':
                properties['configuration'] = self._parse_configuration(child)
            elif child.tag == 'Annotation':
                properties['annotation'] = dict(child.attrib)
                if child.text:
                    properties['annotation']['text'] = child.text
            else:
                properties[child.tag.lower()] = child.text or dict(child.attrib)
                
        return properties
    
    def _parse_configuration(self, config_element) -> Dict[str, Any]:
        """Parse configuration element"""
        config = {}
        
        for child in config_element:
            if child.tag == 'Data':
                config['data'] = self._parse_data_element(child)
            elif child.tag == 'Fields':
                config['fields'] = self._parse_fields_element(child)
            elif len(child) > 0:
                config[child.tag.lower()] = self._parse_configuration(child)
            else:
                config[child.tag.lower()] = child.get('value') or child.text
                
        return config
    
    def _parse_data_element(self, data_element) -> List[List[str]]:
        """Parse data rows from TextInput tool"""
        rows = []
        for row in data_element.findall('r'):
            row_data = []
            for cell in row.findall('c'):
                row_data.append(cell.text or '')
            rows.append(row_data)
        return rows
    
    def _parse_fields_element(self, fields_element) -> List[Dict[str, str]]:
        """Parse fields definition"""
        fields = []
        for field in fields_element.findall('Field'):
            field_info = dict(field.attrib)
            if field.text:
                field_info['text'] = field.text
            fields.append(field_info)
        return fields
    
    def _parse_connection(self, connection_element) -> Dict[str, str]:
        """Parse connection between nodes"""
        origin_elem = connection_element.find('Origin')
        dest_elem = connection_element.find('Destination')
        
        origin = origin_elem.get('ToolID') if origin_elem is not None else None
        destination = dest_elem.get('ToolID') if dest_elem is not None else None
        
        return {
            'origin': origin,
            'destination': destination
        }
    
    def _extract_metadata(self, root) -> Dict[str, Any]:
        """Extract workflow metadata"""
        return {
            'version': root.get('yxmdVer'),
            'created_with': 'Alteryx Designer'
        }


class PythonCodeGenerator:
    """Generates Python code from parsed Alteryx workflow"""
    
    def __init__(self):
        self.tool_mappings = {
            'AlteryxBasePluginsGui.TextInput.TextInput': self._generate_text_input,
            'AlteryxConnectorGui.Download.Download': self._generate_download,
            'AlteryxBasePluginsGui.DbFileInput.DbFileInput': self._generate_file_input,
            'AlteryxBasePluginsGui.DbFileOutput.DbFileOutput': self._generate_file_output,
            'AlteryxBasePluginsGui.AlteryxSelect.AlteryxSelect': self._generate_select,
            'AlteryxBasePluginsGui.Filter.Filter': self._generate_filter,
            'AlteryxBasePluginsGui.Sort.Sort': self._generate_sort,
            'AlteryxBasePluginsGui.Join.Join': self._generate_join,
            'AlteryxBasePluginsGui.Union.Union': self._generate_union,
            'AlteryxBasePluginsGui.Summarize.Summarize': self._generate_summarize,
            'AlteryxBasePluginsGui.Formula.Formula': self._generate_formula,
        }
        
    def generate(self, parsed_workflow: Dict[str, Any]) -> str:
        """Generate Python code from parsed workflow"""
        nodes = parsed_workflow['nodes']
        connections = parsed_workflow['connections']
        
        # Build dependency graph
        node_deps = self._build_dependency_graph(nodes, connections)
        
        # Generate imports
        imports = self._generate_imports(nodes)
        
        # Generate code for each node in dependency order
        code_blocks = []
        processed_nodes = set()
        
        def process_node(node_id: str):
            if node_id in processed_nodes:
                return
                
            node = next(n for n in nodes if n.tool_id == node_id)
            
            # Process dependencies first
            for dep in node_deps.get(node_id, []):
                process_node(dep)
            
            # Generate code for this node
            if node.plugin in self.tool_mappings:
                code = self.tool_mappings[node.plugin](node, node_deps.get(node_id, []))
                if code:
                    code_blocks.append(f"# Node {node_id}: {node.plugin.split('.')[-1]}")
                    code_blocks.append(code)
                    code_blocks.append("")
            
            processed_nodes.add(node_id)
        
        # Process all nodes
        for node in nodes:
            process_node(node.tool_id)
        
        # Combine all parts
        full_code = imports + "\n\n" + "\n".join(code_blocks)
        return full_code
    
    def _build_dependency_graph(self, nodes: List[WorkflowNode], connections: List[Dict]) -> Dict[str, List[str]]:
        """Build dependency graph from connections"""
        deps = {}
        for connection in connections:
            dest = connection.get('destination')
            origin = connection.get('origin')
            
            if dest and origin:
                if dest not in deps:
                    deps[dest] = []
                deps[dest].append(origin)
            
        return deps
    
    def _generate_imports(self, nodes: List[WorkflowNode]) -> str:
        """Generate necessary imports based on tools used"""
        imports = set([
            "import pandas as pd",
            "import numpy as np",
            "from pathlib import Path"
        ])
        
        # Add specific imports based on tools
        for node in nodes:
            if 'Download' in node.plugin:
                imports.add("import requests")
            elif 'DbFile' in node.plugin:
                imports.add("import sqlite3")
                
        return "\n".join(sorted(imports))
    
    def _generate_text_input(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for TextInput tool"""
        config = node.properties.get('configuration', {})
        data = config.get('data', [])
        fields = config.get('fields', [])
        
        if not data:
            return f"df_{node.tool_id} = pd.DataFrame()"
        
        # Extract field names
        field_names = [f.get('name', f'Field{i+1}') for i, f in enumerate(fields)]
        if not field_names and data:
            field_names = [f'Field{i+1}' for i in range(len(data[0]))]
        
        # Generate DataFrame creation
        code = f"# Text Input Data\n"
        code += f"data_{node.tool_id} = {data}\n"
        code += f"df_{node.tool_id} = pd.DataFrame(data_{node.tool_id}, columns={field_names})"
        
        return code
    
    def _generate_download(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Download tool"""
        config = node.properties.get('configuration', {})
        url_field = config.get('urlfield', 'Field1')
        
        if not dependencies:
            return "# Download tool requires input data"
        
        input_df = f"df_{dependencies[0]}"
        
        code = f"# Download from URLs\n"
        code += f"def download_content(url):\n"
        code += f"    try:\n"
        code += f"        response = requests.get(url, timeout=30)\n"
        code += f"        response.raise_for_status()\n"
        code += f"        return response.text\n"
        code += f"    except Exception as e:\n"
        code += f"        print(f'Error downloading {{url}}: {{e}}')\n"
        code += f"        return None\n\n"
        code += f"df_{node.tool_id} = {input_df}.copy()\n"
        code += f"df_{node.tool_id}['DownloadData'] = df_{node.tool_id}['{url_field}'].apply(download_content)"
        
        return code
    
    def _generate_file_input(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for file input"""
        config = node.properties.get('configuration', {})
        file_path = config.get('file', 'input.csv')
        
        code = f"# File Input\n"
        code += f"df_{node.tool_id} = pd.read_csv('{file_path}')"
        
        return code
    
    def _generate_file_output(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for file output"""
        if not dependencies:
            return "# File output requires input data"
            
        config = node.properties.get('configuration', {})
        file_path = config.get('file', 'output.csv')
        input_df = f"df_{dependencies[0]}"
        
        code = f"# File Output\n"
        code += f"{input_df}.to_csv('{file_path}', index=False)"
        
        return code
    
    def _generate_select(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Select tool (column selection/renaming)"""
        if not dependencies:
            return "# Select tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Select/Rename columns\n"
        code += f"df_{node.tool_id} = {input_df}.copy()  # Modify as needed for column selection"
        
        return code
    
    def _generate_filter(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Filter tool"""
        if not dependencies:
            return "# Filter tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Filter data\n"
        code += f"df_{node.tool_id} = {input_df}  # Add filter conditions as needed"
        
        return code
    
    def _generate_sort(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Sort tool"""
        if not dependencies:
            return "# Sort tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Sort data\n"
        code += f"df_{node.tool_id} = {input_df}.sort_values(by=['column_name'])  # Specify sort columns"
        
        return code
    
    def _generate_join(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Join tool"""
        if len(dependencies) < 2:
            return "# Join tool requires two input datasets"
            
        left_df = f"df_{dependencies[0]}"
        right_df = f"df_{dependencies[1]}"
        
        code = f"# Join datasets\n"
        code += f"df_{node.tool_id} = pd.merge({left_df}, {right_df}, on='join_key', how='inner')  # Specify join key and type"
        
        return code
    
    def _generate_union(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Union tool"""
        if len(dependencies) < 2:
            return "# Union tool requires multiple input datasets"
            
        dfs = [f"df_{dep}" for dep in dependencies]
        
        code = f"# Union datasets\n"
        code += f"df_{node.tool_id} = pd.concat([{', '.join(dfs)}], ignore_index=True)"
        
        return code
    
    def _generate_summarize(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Summarize tool"""
        if not dependencies:
            return "# Summarize tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Summarize data\n"
        code += f"df_{node.tool_id} = {input_df}.groupby('group_column').agg({{'value_column': 'sum'}}).reset_index()  # Specify grouping and aggregation"
        
        return code
    
    def _generate_formula(self, node: WorkflowNode, dependencies: List[str]) -> str:
        """Generate code for Formula tool"""
        if not dependencies:
            return "# Formula tool requires input data"
            
        input_df = f"df_{dependencies[0]}"
        code = f"# Formula calculations\n"
        code += f"df_{node.tool_id} = {input_df}.copy()\n"
        code += f"# df_{node.tool_id}['new_column'] = df_{node.tool_id}['existing_column'] * 2  # Add formula logic"
        
        return code


class AlteryxMigrationSystem:
    """Main class for migrating Alteryx workflows to Python"""
    
    def __init__(self):
        self.parser = None
        self.generator = PythonCodeGenerator()
    
    def migrate_workflow(self, workflow_path: str, output_path: Optional[str] = None) -> str:
        """Migrate an Alteryx workflow to Python code"""
        # Parse the workflow
        self.parser = AlteryxParser(workflow_path)
        parsed_workflow = self.parser.parse()
        
        # Generate Python code
        python_code = self.generator.generate(parsed_workflow)
        
        # Save to file if output path provided
        if output_path:
            output_file = Path(output_path)
            output_file.write_text(python_code)
            print(f"Python code saved to: {output_file}")
        
        return python_code
    
    def analyze_workflow(self, workflow_path: str) -> Dict[str, Any]:
        """Analyze an Alteryx workflow and return summary information"""
        self.parser = AlteryxParser(workflow_path)
        parsed_workflow = self.parser.parse()
        
        nodes = parsed_workflow['nodes']
        connections = parsed_workflow['connections']
        
        # Count tools by type
        tool_counts = {}
        for node in nodes:
            tool_name = node.plugin.split('.')[-1] if node.plugin else 'Unknown'
            tool_counts[tool_name] = tool_counts.get(tool_name, 0) + 1
        
        # Identify complexity
        complexity_score = len(nodes) + len(connections)
        complexity_level = 'Simple' if complexity_score < 10 else 'Medium' if complexity_score < 25 else 'Complex'
        
        return {
            'total_nodes': len(nodes),
            'total_connections': len(connections),
            'tool_counts': tool_counts,
            'complexity_level': complexity_level,
            'complexity_score': complexity_score,
            'supported_tools': sum(1 for node in nodes if node.plugin in self.generator.tool_mappings),
            'unsupported_tools': sum(1 for node in nodes if node.plugin not in self.generator.tool_mappings)
        }


def main():
    """Example usage of the migration system"""
    migration_system = AlteryxMigrationSystem()
    
    # Example workflow path (you would replace this with actual path)
    workflow_path = "example_workflow.yxmd"
    
    try:
        # Analyze the workflow first
        analysis = migration_system.analyze_workflow(workflow_path)
        print("Workflow Analysis:")
        print(json.dumps(analysis, indent=2))
        
        # Migrate the workflow
        python_code = migration_system.migrate_workflow(workflow_path, "migrated_workflow.py")
        print("\nGenerated Python Code:")
        print(python_code)
        
    except FileNotFoundError:
        print(f"Workflow file not found: {workflow_path}")
    except Exception as e:
        print(f"Error during migration: {e}")


if __name__ == "__main__":
    main()
