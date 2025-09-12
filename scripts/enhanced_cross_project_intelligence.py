# Enhanced Cross-Project Intelligence System
# Now supports both client projects AND internal initiatives

import os
import json
import asyncio
import asyncpg
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass
from datetime import datetime
import openai

@dataclass
class ProjectMatch:
    id: int
    name: str
    type: str  # 'project' or 'initiative'
    confidence: float
    match_reason: List[str]

@dataclass
class CrossProjectInsight:
    id: str
    text: str
    category: str  # 'action_item', 'decision', 'risk', 'opportunity', 'update', 'resource_need'
    confidence: float
    related_projects: List[ProjectMatch]
    related_initiatives: List[ProjectMatch]
    extracted_at: datetime
    source_document: str
    context: str

class EnhancedCrossProjectIntelligence:
    
    def __init__(self):
        self.db_url = os.getenv('DATABASE_URL')
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        openai.api_key = self.openai_api_key
        
    async def get_db_connection(self):
        """Get database connection"""
        return await asyncpg.connect(self.db_url)
    
    async def process_document(self, document_id: str) -> List[CrossProjectInsight]:
        """Process a document and extract cross-project insights"""
        
        conn = await self.get_db_connection()
        
        try:
            # 1. Get document content
            document = await conn.fetchrow(
                "SELECT * FROM documents WHERE id = $1", document_id
            )
            
            if not document:
                raise ValueError(f"Document {document_id} not found")
            
            # 2. Get all projects and initiatives for matching
            projects = await conn.fetch("SELECT * FROM projects")
            initiatives = await conn.fetch("SELECT * FROM initiatives")
            
            # 3. Extract insights from document using AI
            insights = await self.extract_insights(document['content'])
            
            # 4. For each insight, determine which projects/initiatives it relates to
            enhanced_insights = []
            
            for insight in insights:
                related_projects = self.find_related_projects(insight, projects)
                related_initiatives = self.find_related_initiatives(insight, initiatives)
                
                enhanced_insights.append(CrossProjectInsight(
                    id=f"{document_id}_{int(datetime.now().timestamp())}_{hash(insight['text']) % 1000}",
                    text=insight['text'],
                    category=insight['category'],
                    confidence=insight['confidence'],
                    related_projects=related_projects,
                    related_initiatives=related_initiatives,
                    extracted_at=datetime.now(),
                    source_document=document['title'],
                    context=insight['context']
                ))
            
            # 5. Store insights in database
            await self.store_insights(enhanced_insights, document_id, conn)
            
            return enhanced_insights
            
        finally:
            await conn.close()
    
    async def extract_insights(self, content: str) -> List[Dict[str, Any]]:
        """Extract insights from document content using OpenAI"""
        
        prompt = f"""
        Analyze this meeting transcript/document and extract key insights that would be valuable for project management.
        
        Focus on:
        - Actionable items and decisions
        - Resource needs (hiring, equipment, materials)
        - Process improvements and changes
        - Project updates and status changes
        - Risks and opportunities identified
        - Strategic discussions
        - Budget or timeline impacts
        - Team changes or assignments
        
        For each insight, determine:
        1. The specific text/content
        2. Category: action_item, decision, risk, opportunity, update, resource_need
        3. Confidence level (0-1) - how clear and actionable this insight is
        4. Context (surrounding context that helps understand the insight)
        
        Document content:
        {content}
        
        Return as JSON array with format:
        [{{"text": "insight text", "category": "action_item", "confidence": 0.9, "context": "surrounding context"}}]
        
        Only return valid JSON, no additional text.
        """
        
        try:
            response = await openai.ChatCompletion.acreate(
                model="gpt-4",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=2000,
            )
            
            insights_text = response.choices[0].message.content.strip()
            
            # Parse JSON response
            insights = json.loads(insights_text)
            return insights
            
        except Exception as e:
            print(f"Error extracting insights: {e}")
            return []
    
    def find_related_projects(self, insight: Dict[str, Any], projects: List[Any]) -> List[ProjectMatch]:
        """Find projects related to an insight"""
        matches = []
        
        for project in projects:
            confidence = self.calculate_project_match(insight, project)
            if confidence > 0.3:  # Threshold for relevance
                matches.append(ProjectMatch(
                    id=project['id'],
                    name=project['name'] or 'Unnamed Project',
                    type='project',
                    confidence=confidence,
                    match_reason=self.get_project_match_reasons(insight, project)
                ))
        
        return sorted(matches, key=lambda x: x.confidence, reverse=True)
    
    def find_related_initiatives(self, insight: Dict[str, Any], initiatives: List[Any]) -> List[ProjectMatch]:
        """Find initiatives related to an insight"""
        matches = []
        
        for initiative in initiatives:
            confidence = self.calculate_initiative_match(insight, initiative)
            if confidence > 0.3:  # Threshold for relevance
                matches.append(ProjectMatch(
                    id=initiative['id'],
                    name=initiative['name'] or 'Unnamed Initiative',
                    type='initiative',
                    confidence=confidence,
                    match_reason=self.get_initiative_match_reasons(insight, initiative)
                ))
        
        return sorted(matches, key=lambda x: x.confidence, reverse=True)
    
    def calculate_project_match(self, insight: Dict[str, Any], project: Any) -> float:
        """Calculate how well an insight matches a project"""
        score = 0.0
        insight_lower = insight['text'].lower()
        context_lower = insight['context'].lower()
        
        # Direct name mentions (highest weight)
        if project['name'] and insight_lower.find(project['name'].lower()) != -1:
            score += 0.8
        
        # Alias matches
        if project.get('aliases'):
            for alias in project['aliases']:
                if alias and insight_lower.find(alias.lower()) != -1:
                    score += 0.7
        
        # Keyword matches
        if project.get('keywords'):
            for keyword in project['keywords']:
                if keyword and (insight_lower.find(keyword.lower()) != -1 or 
                              context_lower.find(keyword.lower()) != -1):
                    score += 0.2
        
        # Team member mentions
        if project.get('team_members'):
            for member in project['team_members']:
                if member and (insight_lower.find(member.lower()) != -1 or 
                              context_lower.find(member.lower()) != -1):
                    score += 0.3
        
        # Client/stakeholder mentions
        if project.get('stakeholders'):
            for stakeholder in project['stakeholders']:
                if stakeholder and (insight_lower.find(stakeholder.lower()) != -1 or 
                                  context_lower.find(stakeholder.lower()) != -1):
                    score += 0.4
        
        return min(score, 1.0)  # Cap at 1.0
    
    def calculate_initiative_match(self, insight: Dict[str, Any], initiative: Any) -> float:
        """Calculate how well an insight matches an initiative"""
        score = 0.0
        insight_lower = insight['text'].lower()
        context_lower = insight['context'].lower()
        
        # Direct name mentions
        if initiative['name'] and insight_lower.find(initiative['name'].lower()) != -1:
            score += 0.8
        
        # Category-specific matching
        if initiative.get('category'):
            category_keywords = self.get_initiative_category_keywords(initiative['category'])
            for keyword in category_keywords:
                if insight_lower.find(keyword) != -1 or context_lower.find(keyword) != -1:
                    score += 0.4
        
        # Alias matches
        if initiative.get('aliases'):
            for alias in initiative['aliases']:
                if alias and insight_lower.find(alias.lower()) != -1:
                    score += 0.7
        
        # Keyword matches
        if initiative.get('keywords'):
            for keyword in initiative['keywords']:
                if keyword and (insight_lower.find(keyword.lower()) != -1 or 
                              context_lower.find(keyword.lower()) != -1):
                    score += 0.2
        
        # Owner/team member mentions
        if initiative.get('owner') and insight_lower.find(initiative['owner'].lower()) != -1:
            score += 0.3
        
        if initiative.get('team_members'):
            for member in initiative['team_members']:
                if member and (insight_lower.find(member.lower()) != -1 or 
                              context_lower.find(member.lower()) != -1):
                    score += 0.2
        
        return min(score, 1.0)
    
    def get_initiative_category_keywords(self, category: str) -> List[str]:
        """Get keywords associated with initiative categories"""
        category_map = {
            'hiring': ['hire', 'hiring', 'recruitment', 'recruit', 'candidate', 'interview', 'job description', 'onboard'],
            'operations': ['process', 'operations', 'workflow', 'efficiency', 'procedure', 'system'],
            'process_improvement': ['improve', 'optimization', 'streamline', 'enhance', 'better', 'upgrade'],
            'training': ['training', 'education', 'learn', 'skill', 'development', 'workshop'],
            'technology': ['tech', 'technology', 'software', 'system', 'tool', 'platform', 'upgrade'],
            'compliance': ['compliance', 'regulation', 'audit', 'legal', 'requirement', 'standard'],
            'marketing': ['marketing', 'promotion', 'brand', 'campaign', 'outreach', 'social media'],
            'finance': ['budget', 'cost', 'expense', 'revenue', 'financial', 'accounting', 'invoice']
        }
        
        return category_map.get(category, [])
    
    def get_project_match_reasons(self, insight: Dict[str, Any], project: Any) -> List[str]:
        """Get reasons why an insight matches a project"""
        reasons = []
        insight_lower = insight['text'].lower()
        
        if project['name'] and insight_lower.find(project['name'].lower()) != -1:
            reasons.append('Direct project name mention')
        
        if project.get('team_members'):
            for member in project['team_members']:
                if member and insight_lower.find(member.lower()) != -1:
                    reasons.append('Team member mentioned')
                    break
        
        if project.get('keywords'):
            for keyword in project['keywords']:
                if keyword and insight_lower.find(keyword.lower()) != -1:
                    reasons.append('Keyword match')
                    break
        
        return reasons
    
    def get_initiative_match_reasons(self, insight: Dict[str, Any], initiative: Any) -> List[str]:
        """Get reasons why an insight matches an initiative"""
        reasons = []
        insight_lower = insight['text'].lower()
        
        if initiative['name'] and insight_lower.find(initiative['name'].lower()) != -1:
            reasons.append('Direct initiative name mention')
        
        if initiative.get('category'):
            category_keywords = self.get_initiative_category_keywords(initiative['category'])
            if any(keyword in insight_lower for keyword in category_keywords):
                reasons.append(f'Category match ({initiative["category"]})')
        
        if initiative.get('owner') and insight_lower.find(initiative['owner'].lower()) != -1:
            reasons.append('Owner mentioned')
        
        return reasons
    
    async def store_insights(self, insights: List[CrossProjectInsight], document_id: str, conn):
        """Store insights in database"""
        
        for insight in insights:
            # Store insights for projects
            for project in insight.related_projects:
                await conn.execute("""
                    INSERT INTO project_insights (project_id, text, category, meeting_id, created_at)
                    VALUES ($1, $2, $3, $4, $5)
                """, project.id, insight.text, insight.category, document_id, insight.extracted_at)
            
            # Store insights for initiatives
            for initiative in insight.related_initiatives:
                await conn.execute("""
                    INSERT INTO initiative_insights (initiative_id, text, category, document_id, confidence, match_reasons, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                """, initiative.id, insight.text, insight.category, document_id, initiative.confidence, initiative.match_reason, insight.extracted_at)


# API function for external calls
async def process_document_insights(document_id: str) -> Dict[str, Any]:
    """Process a document and return insights"""
    try:
        processor = EnhancedCrossProjectIntelligence()
        insights = await processor.process_document(document_id)
        
        return {
            "success": True,
            "insights": [
                {
                    "id": insight.id,
                    "text": insight.text,
                    "category": insight.category,
                    "confidence": insight.confidence,
                    "related_projects": [
                        {"id": p.id, "name": p.name, "type": p.type, "confidence": p.confidence}
                        for p in insight.related_projects
                    ],
                    "related_initiatives": [
                        {"id": i.id, "name": i.name, "type": i.type, "confidence": i.confidence}
                        for i in insight.related_initiatives
                    ],
                    "source_document": insight.source_document,
                    "extracted_at": insight.extracted_at.isoformat()
                }
                for insight in insights
            ],
            "message": f"Processed {len(insights)} insights across {sum(len(i.related_projects) + len(i.related_initiatives) for i in insights)} projects and initiatives"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    # Test the system
    import sys
    if len(sys.argv) > 1:
        document_id = sys.argv[1]
        result = asyncio.run(process_document_insights(document_id))
        print(json.dumps(result, indent=2))
    else:
        print("Usage: python enhanced_cross_project_intelligence.py <document_id>")
