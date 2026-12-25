import { defineRouteMiddleware } from '@astrojs/starlight/route-data';

// This site tells 2 stories: the download, and the haus where we build it. A page below
// architecture/ or operations/ describes the haus, so it says so in 1 quiet line at the top.
// Without the line, a reader with a new Mac tries commands that only work in our haus.

// These pages below architecture/ and operations/ are about the download or the project, or the page
// says itself which part is in the download.
const ABOUT_THE_DOWNLOAD = [
	'architecture/overview',
	'architecture/sanctum-cli',
	'architecture/wintermute-switchboard',
	'operations/backup-restore',
	'operations/beta-readiness',
	'operations/naming',
	'operations/privacy',
	'operations/roadmap',
	'operations/stability-window',
	'operations/the-arcs',
	'operations/troubleshooting',
	'operations/upgrade-path',
];

// These pages outside architecture/ and operations/ are about the haus.
const ABOUT_THE_HAUS = [
	'guides/autoresearch',
	'guides/home-assistant',
	'guides/memory-vault',
	'guides/parent-unlock',
	'guides/service-graph',
	'guides/skills',
	'reference/cli',
	'reference/launchagents',
	'reference/launchagents-audit',
	'reference/launchagents-catalog',
	'reference/service-inventory',
	'reference/shell-api',
	'reference/signal-cli-api',
	'reference/typescript-api',
];

const LINE =
	'<span class="haus-note">This page describes the haus where we build Sanctum. <a href="/getting-started/what-is-sanctum/#what-you-get-today-and-what-we-run">This table</a> says which part is in the download.</span>';

export function describesTheHaus(id: string): boolean {
	if (ABOUT_THE_HAUS.includes(id)) return true;
	if (ABOUT_THE_DOWNLOAD.includes(id)) return false;
	// A field note has its date in its name, and it always tells of the haus.
	if (/^operations\/20\d\d-/.test(id)) return false;
	return /^(architecture|operations)\//.test(id);
}

export const onRequest = defineRouteMiddleware((context) => {
	const { id, entry } = context.locals.starlightRoute;
	if (!entry.data.banner && describesTheHaus(id)) entry.data.banner = { content: LINE };
});
