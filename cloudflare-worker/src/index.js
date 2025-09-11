/**
 * Cloudflare Worker: Fireflies to Supabase Sync with Vectorization Trigger
 * This worker syncs meeting transcripts from Fireflies and triggers vectorization
 */

// Environment variables needed:
// FIREFLIES_API_KEY - Your Fireflies API key
// SUPABASE_URL - Your Supabase project URL  
// SUPABASE_SERVICE_KEY - Supabase service role key
// VECTORIZATION_API_URL - Railway vectorization API URL

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    
    // CORS headers
    const corsHeaders = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, Authorization',
    };
    
    if (request.method === 'OPTIONS') {
      return new Response(null, { headers: corsHeaders });
    }
    
    try {
      // Route handling
      if (url.pathname === '/') {
        return new Response(JSON.stringify({
          service: 'Fireflies Sync Worker',
          version: '1.0.0',
          endpoints: ['/sync', '/health', '/trigger', '/status'],
          description: 'Syncs meetings from Fireflies to Supabase and triggers vectorization'
        }), {
          headers: { ...corsHeaders, 'Content-Type': 'application/json' }
        });
      }
      
      if (url.pathname === '/health') {
        return new Response(JSON.stringify({
          status: 'healthy',
          timestamp: new Date().toISOString(),
          environment: {
            hasFirefliesKey: !!env.FIREFLIES_API_KEY,
            hasSupabaseUrl: !!env.SUPABASE_URL,
            hasSupabaseKey: !!env.SUPABASE_SERVICE_KEY,
            hasVectorizationUrl: !!env.VECTORIZATION_API_URL
          }
        }), {
          headers: { ...corsHeaders, 'Content-Type': 'application/json' }
        });
      }
      
      if (url.pathname === '/sync' && (request.method === 'POST' || request.method === 'GET')) {
        return await handleFirefliesSync(env);
      }
      
      if (url.pathname === '/trigger' && request.method === 'POST') {
        const body = await request.json();
        return await handleVectorizationTrigger(env, body);
      }
      
      if (url.pathname === '/status') {
        return await handleStatus(env);
      }
      
      return new Response('Not Found', { 
        status: 404, 
        headers: corsHeaders 
      });
      
    } catch (error) {
      console.error('Worker error:', error);
      return new Response(JSON.stringify({
        error: error.message,
        timestamp: new Date().toISOString()
      }), {
        status: 500,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' }
      });
    }
  },

  // Cron trigger for automated sync
  async scheduled(event, env, ctx) {
    console.log('Cron trigger fired:', event.cron);
    
    try {
      const result = await handleFirefliesSync(env, true);
      console.log('Scheduled sync result:', result);
    } catch (error) {
      console.error('Scheduled sync failed:', error);
    }
  }
};

async function handleFirefliesSync(env, isScheduled = false) {
  const startTime = Date.now();
  
  try {
    // Validate environment
    if (!env.FIREFLIES_API_KEY) {
      throw new Error('FIREFLIES_API_KEY not configured');
    }
    if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_KEY) {
      throw new Error('Supabase configuration missing');
    }
    
    console.log('Starting Fireflies sync...');
    
    // 1. Fetch recent meetings from Fireflies
    const meetings = await fetchFirefliesMeetings(env.FIREFLIES_API_KEY);
    console.log(`Fetched ${meetings.length} meetings from Fireflies`);
    
    if (meetings.length === 0) {
      return new Response(JSON.stringify({
        success: true,
        message: 'No new meetings to sync',
        meetingsProcessed: 0,
        processingTime: Date.now() - startTime
      }), {
        headers: { 'Content-Type': 'application/json' }
      });
    }
    
    // 2. Check which meetings are new
    const newMeetings = await filterNewMeetings(env, meetings);
    console.log(`${newMeetings.length} new meetings to process`);
    
    // 3. Store new meetings in Supabase
    const storedMeetings = await storeMeetingsInSupabase(env, newMeetings);
    console.log(`Stored ${storedMeetings.length} meetings in Supabase`);
    
    // 4. Trigger vectorization for new meetings
    let vectorizationResults = [];
    if (env.VECTORIZATION_API_URL && storedMeetings.length > 0) {
      vectorizationResults = await triggerVectorization(env, storedMeetings);
      console.log(`Triggered vectorization for ${vectorizationResults.length} meetings`);
    }
    
    const result = {
      success: true,
      message: `Processed ${storedMeetings.length} new meetings`,
      meetingsProcessed: storedMeetings.length,
      vectorizationTriggered: vectorizationResults.length,
      processingTime: Date.now() - startTime,
      isScheduled
    };
    
    return new Response(JSON.stringify(result), {
      headers: { 'Content-Type': 'application/json' }
    });
    
  } catch (error) {
    console.error('Sync failed:', error);
    
    const errorResult = {
      success: false,
      error: error.message,
      processingTime: Date.now() - startTime,
      isScheduled
    };
    
    return new Response(JSON.stringify(errorResult), {
      status: 500,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}

async function fetchFirefliesMeetings(apiKey, limit = 10) {
  const query = `
    query GetRecentMeetings {
      transcripts(limit: ${limit}) {
        id
        title
        date
        dateString
        duration
        host_email
        organizer_email
        participants
        transcript_url
        summary {
          overview
          keywords
          action_items
        }
      }
    }
  `;
  
  const response = await fetch('https://api.fireflies.ai/graphql', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${apiKey}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ query })
  });
  
  if (!response.ok) {
    throw new Error(`Fireflies API error: ${response.status}`);
  }
  
  const data = await response.json();
  
  if (data.errors) {
    throw new Error(`Fireflies GraphQL errors: ${JSON.stringify(data.errors)}`);
  }
  
  return data.data.transcripts || [];
}

async function filterNewMeetings(env, meetings) {
  // Query Supabase to check which meetings already exist
  const existingIds = new Set();
  
  try {
    // Check existing meetings
    const response = await fetch(`${env.SUPABASE_URL}/rest/v1/meetings?select=fireflies_id`, {
      headers: {
        'Authorization': `Bearer ${env.SUPABASE_SERVICE_KEY}`,
        'apikey': env.SUPABASE_SERVICE_KEY,
        'Content-Type': 'application/json'
      }
    });
    
    if (response.ok) {
      const existingMeetings = await response.json();
      existingMeetings.forEach(meeting => {
        if (meeting.fireflies_id) {
          existingIds.add(meeting.fireflies_id);
        }
      });
    }
  } catch (error) {
    console.warn('Could not check existing meetings, proceeding with all:', error);
  }
  
  return meetings.filter(meeting => !existingIds.has(meeting.id));
}

async function storeMeetingsInSupabase(env, meetings) {
  const storedMeetings = [];
  
  for (const meeting of meetings) {
    try {
      const meetingData = {
        fireflies_id: meeting.id,
        title: meeting.title,
        date: new Date(meeting.date * 1000).toISOString(),
        duration: meeting.duration,
        host_email: meeting.host_email,
        organizer_email: meeting.organizer_email,
        participants: meeting.participants,
        transcript_url: meeting.transcript_url,
        metadata: {
          dateString: meeting.dateString,
          summary: meeting.summary
        },
        processing_status: 'pending',
        source: 'fireflies',
        created_at: new Date().toISOString()
      };
      
      const response = await fetch(`${env.SUPABASE_URL}/rest/v1/meetings`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${env.SUPABASE_SERVICE_KEY}`,
          'apikey': env.SUPABASE_SERVICE_KEY,
          'Content-Type': 'application/json',
          'Prefer': 'return=representation'
        },
        body: JSON.stringify(meetingData)
      });
      
      if (response.ok) {
        const stored = await response.json();
        storedMeetings.push(stored[0]);
        console.log(`Stored meeting: ${meeting.title}`);
      } else {
        console.error(`Failed to store meeting ${meeting.title}:`, await response.text());
      }
      
    } catch (error) {
      console.error(`Error storing meeting ${meeting.title}:`, error);
    }
  }
  
  return storedMeetings;
}

async function triggerVectorization(env, meetings) {
  const results = [];
  
  for (const meeting of meetings) {
    try {
      const response = await fetch(`${env.VECTORIZATION_API_URL}/api/vectorize`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          document_id: meeting.id,
          document_type: 'meeting',
          force_revectorize: false,
          use_intelligent_chunking: true
        })
      });
      
      if (response.ok) {
        const result = await response.json();
        results.push(result);
        console.log(`Triggered vectorization for meeting: ${meeting.title}`);
      } else {
        console.error(`Failed to trigger vectorization for ${meeting.title}:`, await response.text());
      }
      
    } catch (error) {
      console.error(`Error triggering vectorization for ${meeting.title}:`, error);
    }
  }
  
  return results;
}

async function handleVectorizationTrigger(env, body) {
  // Manual vectorization trigger endpoint
  const { document_id, force_revectorize = false } = body;
  
  if (!document_id) {
    return new Response(JSON.stringify({
      error: 'document_id is required'
    }), {
      status: 400,
      headers: { 'Content-Type': 'application/json' }
    });
  }
  
  try {
    const response = await fetch(`${env.VECTORIZATION_API_URL}/api/vectorize`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        document_id,
        document_type: 'meeting',
        force_revectorize,
        use_intelligent_chunking: true
      })
    });
    
    const result = await response.json();
    
    return new Response(JSON.stringify(result), {
      status: response.status,
      headers: { 'Content-Type': 'application/json' }
    });
    
  } catch (error) {
    return new Response(JSON.stringify({
      error: error.message
    }), {
      status: 500,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}

async function handleStatus(env) {
  try {
    // Check Supabase connection
    const supabaseResponse = await fetch(`${env.SUPABASE_URL}/rest/v1/meetings?select=count&limit=1`, {
      headers: {
        'Authorization': `Bearer ${env.SUPABASE_SERVICE_KEY}`,
        'apikey': env.SUPABASE_SERVICE_KEY
      }
    });
    
    const supabaseHealthy = supabaseResponse.ok;
    
    // Check vectorization API
    let vectorizationHealthy = false;
    if (env.VECTORIZATION_API_URL) {
      try {
        const vectorResponse = await fetch(`${env.VECTORIZATION_API_URL}/health`);
        vectorizationHealthy = vectorResponse.ok;
      } catch (e) {
        // API might not be available
      }
    }
    
    return new Response(JSON.stringify({
      status: 'operational',
      timestamp: new Date().toISOString(),
      services: {
        supabase: supabaseHealthy ? 'healthy' : 'unhealthy',
        vectorization: vectorizationHealthy ? 'healthy' : 'unknown'
      },
      environment: {
        hasFirefliesKey: !!env.FIREFLIES_API_KEY,
        hasSupabaseConfig: !!(env.SUPABASE_URL && env.SUPABASE_SERVICE_KEY),
        hasVectorizationConfig: !!env.VECTORIZATION_API_URL
      }
    }), {
      headers: { 'Content-Type': 'application/json' }
    });
    
  } catch (error) {
    return new Response(JSON.stringify({
      status: 'error',
      error: error.message
    }), {
      status: 500,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}