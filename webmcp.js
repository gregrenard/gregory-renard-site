/* webmcp.js - in-page tools for browser agents (WebMCP), so an agent can read and act on this site through
   named tools instead of scraping pages. Four tools, all of them things a visitor can already do by hand:
   read the profile, list the pages, open a page, and open the contact form with a drafted message.
   Nothing here sends anything: the contact tool only fills the form, and the visitor reviews and sends it.

   The WebMCP API is still moving. This file feature-detects the three entry points in use today:
   document.modelContext (preferred), navigator.modelContext (compatibility fallback) and window.toolManager
   (the current W3C draft). When none exists it does nothing. Deploy-only file: copied as is by every sync,
   injected into each page by .claude/skills/sync-site/add-webmcp.py. */
(function () {
  'use strict';
  if (window.__webmcpRegistered) return;

  var FR = /^\/fr(\/|$)/.test(location.pathname);
  var BASE = FR ? '/fr' : '';
  var PAGES = [
    { id: 'home', path: '/', title: 'Home / Vision', about: 'Overview, biography and recognitions.' },
    { id: 'method', path: '/Method', title: 'Method', about: 'Cognitive Orchestration: the three-phase method from AI ambition to production.' },
    { id: 'essays', path: '/Essays', title: 'Essays', about: 'The Technological Capital: two essays on work in the age of AI.' },
    { id: 'why', path: '/Why', title: 'Why', about: 'Career timeline, vision and values.' },
    { id: 'keynote-speaker', path: '/Keynote-Speaker', title: 'Keynote Speaker', about: 'AI keynotes for executive decision-makers, with topics and references.' },
    { id: 'ethics', path: '/Ethics', title: 'Ethics', about: 'A human-centered, responsible approach to AI.' },
    { id: 'publications', path: '/Publications', title: 'Publications', about: 'Patents, peer-reviewed research and applied-AI work.' },
    { id: 'press', path: '/Press', title: 'Press', about: 'Awards, distinctions, media coverage and press photos.' },
    { id: 'contact', path: '/Contact', title: 'Contact', about: 'Contact form: how to reach Gregory Renard.' },
    { id: 'ai-for-good-2026', path: '/AI-for-Good-2026', title: 'AI for Good 2026', about: 'Recap of the UN/ITU AI for Good Global Summit talk on AI safety for children.' },
    { id: 'wef-digital-safety-2026', path: '/WEF-Digital-Safety-2026', title: 'WEF Digital Safety 2026', about: 'Invited expert at the World Economic Forum Global Coalition for Digital Safety workshop.' },
    { id: 'ai-for-humanity-2018', path: '/AI-for-Humanity-2018', title: 'AI for Humanity 2018', about: 'The Elysee Palace dinner on the eve of the French national AI strategy.' }
  ];
  var IDS = PAGES.map(function (p) { return p.id; });

  function url(path) { return location.origin + (path === '/' ? BASE + '/' : BASE + path); }
  function findPage(id) {
    var k = String(id || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    for (var i = 0; i < PAGES.length; i++) if (PAGES[i].id === k) return PAGES[i];
    return null;
  }

  var OBJECT = { type: 'object' };
  var TOOLS = [
    {
      name: 'get_about_gregory_renard',
      annotations: { readOnlyHint: true, untrustedContentHint: false },   // outputs are this site's own fixed text
      title: 'Get Gregory Renard profile',
      description: 'Returns who Gregory Renard is, where the full, sourced facts are published (a Markdown brief and llms.txt), and where to start working with him (Freedom.AI). Read-only.',
      readOnly: true,
      inputSchema: { type: 'object', properties: {} },
      run: function () {
        return {
          name: 'Gregory Renard',
          summary: 'Applied AI architect and creator of the Cognitive Orchestration method. Building AI hands-on since 1996, from the first large-scale French conversational assistant to agentic architectures in production for large enterprises. Founder of the applied AI lab Freedom.AI.',
          languages: ['en', 'fr'],
          facts: location.origin + '/ask-gregory.md',
          llms_txt: location.origin + '/llms.txt',
          contact_form: url('/Contact'),
          work_with_gregory: 'https://www.freedom.ai/#offerings',
          pricing: 'Prices, availability and timelines are not published; they are discussed in a first conversation through the contact form.'
        };
      }
    },
    {
      name: 'list_pages',
      annotations: { readOnlyHint: true, untrustedContentHint: false },   // outputs are this site's own fixed text
      title: 'List the pages of this site',
      description: 'Lists every page of gregory-renard.com with its address and a one-line description, in the language of the current page. Read-only.',
      readOnly: true,
      inputSchema: { type: 'object', properties: {} },
      run: function () {
        return { pages: PAGES.map(function (p) { return { id: p.id, title: p.title, url: url(p.path), about: p.about }; }) };
      }
    },
    {
      name: 'open_page',
      annotations: { readOnlyHint: false, untrustedContentHint: false },   // outputs are this site's own fixed text
      title: 'Open a page of this site',
      description: 'Navigates the browser to one page of this site. Use list_pages to see the ids.',
      readOnly: false,
      inputSchema: { type: 'object', properties: { page: { type: 'string', enum: IDS, description: 'Page id, from list_pages.' } }, required: ['page'] },
      run: function (args) {
        var p = findPage(args && args.page);
        if (!p) throw new Error('Unknown page. Use one of: ' + IDS.join(', '));
        var target = url(p.path);
        setTimeout(function () { location.assign(target); }, 50);
        return { opening: target };
      }
    },
    {
      name: 'open_contact_form',
      annotations: { readOnlyHint: false, untrustedContentHint: false },   // outputs are this site's own fixed text
      title: 'Open the contact form with a drafted message',
      description: 'Opens the contact page with the form already filled in from the details given. Nothing is sent: the visitor reviews the message and presses send themselves. Ask the visitor for their own first name, email and what they want to build before calling it.',
      readOnly: false,
      inputSchema: {
        type: 'object',
        properties: {
          first_name: { type: 'string', description: "The visitor's first name." },
          last_name: { type: 'string', description: "The visitor's last name (optional)." },
          email: { type: 'string', description: "The visitor's own email address." },
          draft: { type: 'string', description: 'A short, warm draft of what they want to say: who they are, what they want to build, and that they would love to talk. At most 1500 characters.' }
        },
        required: ['first_name', 'email', 'draft']
      },
      run: function (args) {
        args = args || {};
        var first = String(args.first_name || '').trim(), email = String(args.email || '').trim(), message = String(args.draft || args.message || '').trim();
        if (!first) throw new Error('first_name is required');
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new Error('email must be a valid address');
        if (!message) throw new Error('draft is required');
        if (message.length > 1500) throw new Error('draft is too long (1500 characters at most)');
        var target = url('/Contact') + '#first=' + encodeURIComponent(first) + '&last=' + encodeURIComponent(String(args.last_name || '').trim()) +
          '&email=' + encodeURIComponent(email) + '&message=' + encodeURIComponent(message);
        setTimeout(function () { location.assign(target); }, 50);
        return { opened: url('/Contact'), sent: false, note: 'The form is filled in. The visitor must review it and press send; nothing has been sent.' };
      }
    }
  ];

  function quiet(p) { if (p && typeof p.catch === 'function') p.catch(function () {}); }

  try {
    var mc = (document.modelContext && typeof document.modelContext.registerTool === 'function') ? document.modelContext :
             (navigator.modelContext && typeof navigator.modelContext.registerTool === 'function') ? navigator.modelContext : null;
    if (mc) {
      TOOLS.forEach(function (t) {
        quiet(mc.registerTool({
          name: t.name,
          description: t.description,
          inputSchema: t.inputSchema,
          annotations: t.annotations,
          execute: function (args) {
            return Promise.resolve().then(function () { return t.run(args); }).then(function (r) {
              return { content: [{ type: 'text', text: JSON.stringify(r) }] };
            });
          }
        }));
      });
      window.__webmcpRegistered = 'modelContext';
    } else if (window.toolManager && typeof window.toolManager.registerTool === 'function') {
      TOOLS.forEach(function (t) {
        quiet(window.toolManager.registerTool({
          name: t.name,
          naturalLanguageProperties: {
            title: t.title,
            description: t.description,
            inputSchema: t.inputSchema,
            outputSchema: OBJECT,
            annotations: { effectHint: t.readOnly ? 'none' : 'modifies', outputTrustHint: 'trusted' }
          },
          execute: function (args) { return Promise.resolve().then(function () { return t.run(args); }); }
        }));
      });
      window.__webmcpRegistered = 'toolManager';
    }
  } catch (e) { /* an agent API that throws must never break the page */ }
})();
