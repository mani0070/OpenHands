#!/usr/bin/env python3
import json
import os
import sys

from jira import JIRA

# Lazy initialization of JIRA client
_jira = None


def get_jira():
    global _jira
    if _jira is None:
        _jira = JIRA(
            server=os.getenv('JIRA_SITE'),
            basic_auth=(os.getenv('JIRA_EMAIL'), os.getenv('JIRA_TOKEN')),
        )
    return _jira


TOOLS = [
    {
        'name': 'jira_search_issues',
        'description': 'Search issues with JQL',
        'parameters': {
            'type': 'object',
            'properties': {'jql': {'type': 'string'}},
            'required': ['jql'],
        },
    },
    {
        'name': 'jira_create_issue',
        'description': 'Create issue',
        'parameters': {
            'type': 'object',
            'properties': {
                'project': {'type': 'string'},
                'summary': {'type': 'string'},
                'issuetype': {'type': 'string'},
            },
            'required': ['project', 'summary'],
        },
    },
    {
        'name': 'jira_add_comment',
        'description': 'Add comment to issue',
        'parameters': {
            'type': 'object',
            'properties': {
                'issue_key': {'type': 'string'},
                'comment': {'type': 'string'},
            },
            'required': ['issue_key', 'comment'],
        },
    },
    {
        'name': 'jira_transition',
        'description': 'Transition issue',
        'parameters': {
            'type': 'object',
            'properties': {
                'issue_key': {'type': 'string'},
                'status': {'type': 'string'},
            },
            'required': ['issue_key', 'status'],
        },
    },
]


def handle(req):
    method = req['method']
    if method == 'initialize':
        return {
            'protocolVersion': '2024-11-05',
            'capabilities': {},
            'serverInfo': {'name': 'jira-local', 'version': '1.0'},
        }
    if method == 'tools/list':
        return {'tools': TOOLS}
    if method == 'tools/call':
        name = req['params']['name']
        args = req['params']['arguments']

        if name == 'jira_search_issues':
            issues = get_jira().search_issues(args['jql'], maxResults=50)
            return {
                'content': [
                    {
                        'type': 'text',
                        'text': json.dumps(
                            [
                                {
                                    'key': i.key,
                                    'summary': i.fields.summary,
                                    'status': i.fields.status.name,
                                }
                                for i in issues
                            ],
                            indent=2,
                        ),
                    }
                ]
            }

        if name == 'jira_create_issue':
            issue = get_jira().create_issue(
                project=args['project'],
                summary=args['summary'],
                issuetype=args.get('issuetype', 'Task'),
            )
            return {'content': [{'type': 'text', 'text': f'Created {issue.key}'}]}

        if name == 'jira_add_comment':
            get_jira().add_comment(args['issue_key'], args['comment'])
            return {
                'content': [
                    {'type': 'text', 'text': f'Comment added to {args["issue_key"]}'}
                ]
            }

        if name == 'jira_transition':
            transitions = get_jira().transitions(args['issue_key'])
            target = next(
                (t for t in transitions if t['name'].lower() == args['status'].lower()),
                None,
            )
            if target:
                get_jira().transition_issue(args['issue_key'], target['id'])
                return {
                    'content': [
                        {
                            'type': 'text',
                            'text': f'Moved {args["issue_key"]} → {args["status"]}',
                        }
                    ]
                }
            return {
                'content': [
                    {'type': 'text', 'text': f"Status '{args['status']}' not found"}
                ]
            }


for line in sys.stdin:
    req = json.loads(line)
    resp = handle(req)
    print(
        json.dumps(
            {'jsonrpc': '2.0', 'id': req['id'], 'result': resp} if 'id' in req else resp
        )
    )
    sys.stdout.flush()
