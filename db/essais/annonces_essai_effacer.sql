-- Efface les annonces d'essai de la bourse (D126) et les membres d'essai, avec leurs bateaux (cascade). Une commande.
BEGIN; DELETE FROM annonces WHERE essai; DELETE FROM auth.users WHERE email LIKE 'essai-%@portolea.invalid'; COMMIT;
