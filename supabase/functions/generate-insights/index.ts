import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
}

serve(async (req) => {
  // Handle CORS preflight requests
  if (req.method === 'OPTIONS') {
    return new Response('ok', { headers: corsHeaders })
  }

  try {
    console.log('🚀 SUPABASE EDGE FUNCTION: Generate Insights')
    
    // Initialize Supabase client
    const supabaseClient = createClient(
      Deno.env.get('SUPABASE_URL') ?? '',
      Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
    )

    const openaiApiKey = Deno.env.get('OPENAI_API_KEY')
    if (!openaiApiKey) {
      throw new Error('OPENAI_API_KEY not configured')
    }

    // Find documents needing insights
    const { data: docs, error: docError } = await supabaseClient
      .from('documents')
      .select(`
        id, title, content, created_at,
        project_insights!left(id),
        initiative_insights!left(id)
      `)
      .eq('processing_status', 'completed')
      .not('content', 'is', null)
      .gte('created_at', new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString()) // Last 24 hours
      .limit(10)

    if (docError) {
      throw new Error(`Database error: ${docError.message}`)
    }

    // Filter docs without insights
    const docsNeedingInsights = docs.filter(doc => 
      doc.project_insights.length === 0 && doc.initiative_insights.length === 0
    )

    console.log(`📄 Found ${docsNeedingInsights.length} documents needing insights`)

    if (docsNeedingInsights.length === 0) {
      return new Response(
        JSON.stringify({ 
          success: true, 
          message: 'No documents need processing',
          processed: 0 
        }),
        { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      )
    }

    // Get projects and initiatives for matching
    const [projectsResult, initiativesResult] = await Promise.all([
      supabaseClient.from('projects').select('*'),
      supabaseClient.from('initiatives').select('*')
    ])

    if (projectsResult.error) throw new Error(`Projects error: ${projectsResult.error.message}`)
    if (initiativesResult.error) throw new Error(`Initiatives error: ${initiativesResult.error.message}`)

    const projects = projectsResult.data || []
    const initiatives = initiativesResult.data || []

    console.log(`🏗️ Loaded ${projects.length} projects, ${initiatives.length} initiatives`)

    let totalInsights = 0

    // Process each document
    for (const doc of docsNeedingInsights) {
      try {
        console.log(`🔄 Processing: ${doc.title}`)

        // Call OpenAI API
        const prompt = `Analyze this meeting/document and extract key actionable insights.

Title: ${doc.title}
Content: ${doc.content?.substring(0, 3000)}

Extract insights as JSON array:
[{"text": "insight text", "category": "action_item", "confidence": 0.8}]

Focus on:
- Action items and assignments
- Important decisions  
- Risks and issues
- Project updates
- Resource needs

Return only valid JSON, no additional text.`

        const openaiResponse = await fetch('https://api.openai.com/v1/chat/completions', {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${openaiApiKey}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            model: 'gpt-4',
            messages: [{ role: 'user', content: prompt }],
            temperature: 0.3,
            max_tokens: 1000,
          }),
        })

        if (!openaiResponse.ok) {
          throw new Error(`OpenAI API error: ${openaiResponse.status}`)
        }

        const openaiData = await openaiResponse.json()
        const insightsText = openaiData.choices[0]?.message?.content

        if (!insightsText) {
          console.log(`❌ No insights returned for ${doc.title}`)
          continue
        }

        const insights = JSON.parse(insightsText)
        const docTextLower = (doc.title + ' ' + (doc.content || '')).toLowerCase()

        // Match insights to projects and initiatives
        for (const insight of insights) {
          const insightTextLower = insight.text.toLowerCase()

          // Match to projects
          for (const project of projects) {
            if (project.name && (
              insightTextLower.includes(project.name.toLowerCase()) ||
              docTextLower.includes(project.name.toLowerCase())
            )) {
              await supabaseClient
                .from('project_insights')
                .insert({
                  project_id: project.id,
                  text: insight.text,
                  category: insight.category || 'update',
                  meeting_id: doc.id,
                })

              totalInsights++
              break
            }
          }

          // Match to initiatives
          for (const initiative of initiatives) {
            if (initiative.name && (
              insightTextLower.includes(initiative.name.toLowerCase()) ||
              (initiative.keywords && initiative.keywords.some(kw => 
                insightTextLower.includes(kw.toLowerCase())
              ))
            )) {
              await supabaseClient
                .from('initiative_insights')
                .insert({
                  initiative_id: initiative.id,
                  text: insight.text,
                  category: insight.category || 'update',
                  document_id: doc.id,
                  confidence: insight.confidence || 0.7,
                })

              totalInsights++
              break
            }
          }
        }

        console.log(`✅ Processed ${insights.length} insights for ${doc.title}`)

      } catch (error) {
        console.error(`❌ Error processing ${doc.title}:`, error)
        continue
      }
    }

    console.log(`🎉 COMPLETE: Generated ${totalInsights} total insights`)

    return new Response(
      JSON.stringify({ 
        success: true, 
        processed: docsNeedingInsights.length,
        insights_generated: totalInsights,
        message: `Successfully generated ${totalInsights} insights from ${docsNeedingInsights.length} documents`
      }),
      { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    )

  } catch (error) {
    console.error('❌ Edge function error:', error)
    
    return new Response(
      JSON.stringify({ 
        success: false, 
        error: error.message 
      }),
      { 
        status: 500,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' } 
      }
    )
  }
})
