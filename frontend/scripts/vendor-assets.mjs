// Copy runtime assets locally. Package installation is a development step only.
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const swagger=path.join(root,'public/vendor/swagger')
fs.mkdirSync(swagger,{recursive:true})
for(const file of ['swagger-ui-bundle.js','swagger-ui.css','favicon-32x32.png','LICENSE']){
  fs.copyFileSync(path.join(root,'node_modules/swagger-ui-dist',file),path.join(swagger,file))
}
