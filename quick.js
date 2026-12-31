'use strict';
importScripts('callbacks.js');
self.onmessage = ({data})=>self.postMessage(self.PPCallbacks.check(data));
