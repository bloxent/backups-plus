<?php

declare(strict_types=1);

namespace Backups;

use Illuminate\Contracts\Queue\ShouldBeUnique;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Bus\Dispatchable;
use Illuminate\Foundation\Queue\Queueable;

/** What the minute asks a node for, see TickCommand::askNodes. One at a time. */
final class Asking implements ShouldBeUnique, ShouldQueue
{
    use Dispatchable;
    use Queueable;

    public int $tries = 1;

    public int $timeout = 58;

    public int $uniqueFor = 120;

    public function handle(): void
    {
        gc_collect_cycles();
        Options::fresh();
        TickCommand::askNodes(time() + 45);
    }
}
