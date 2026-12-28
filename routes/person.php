<?php

use Backups\SignInController;
use Illuminate\Support\Facades\Route;

// /extensions/backups-plus, for people who are signed in: Google and Microsoft send the browser here, so it needs the session. The controller
// lets administrators through only.
Route::get('/signed-in', [SignInController::class, 'back'])->middleware('throttle:30,1,backups-plus-signin');
