import React from'react';import{createRoot}from'react-dom/client';import{Amplify}from'aws-amplify';import{ThemeProvider}from'@aws-amplify/ui-react';import App from'./App.jsx';import'@aws-amplify/ui-react/styles.css';import'./style.css';
const identityPoolId=import.meta.env.VITE_AWS_IDENTITY_POOL_ID;
if(identityPoolId)Amplify.configure({Auth:{Cognito:{identityPoolId,allowGuestAccess:true}}});
createRoot(document.getElementById('root')).render(<ThemeProvider><App/></ThemeProvider>);
